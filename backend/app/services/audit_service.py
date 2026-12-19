import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.security import redact_sensitive_text
from app.db.supabase_client import db_manager
from app.schemas.audit import AuditLogEntry, AuditLogListResponse

AUDIT_LOG_FILE = Path(__file__).resolve().parent.parent.parent / "uploads" / "audit_logs.jsonl"

_FORBIDDEN_META_KEYS = {
    "password",
    "password_hash",
    "new_password",
    "token",
    "access_token",
    "refresh_token",
    "authorization",
    "secret",
    "api_key",
    "service_role",
    "service_role_key",
    "supabase_service_role_key",
    "supabase_access_token",
    "supabase_db_url",
    "database_url",
    "otp",
    "pin",
    "upi_pin",
    "mpin",
    "cvv",
    "cvc",
}

_ALLOWED_ROLES = {"VICTIM", "HELPER", "ADMIN", "ANONYMOUS", "SYSTEM"}
_ALLOWED_RESULTS = {"SUCCESS", "DENIED", "RATE_LIMITED", "FAILED", "ERROR"}


def _mask_sensitive_string(key: str, val: str) -> str:
    cleaned = redact_sensitive_text(val)
    k = key.lower()
    if "email" in k and "@" in cleaned:
        local, dom = cleaned.split("@", 1)
        return f"{local[0]}***@{dom}" if len(local) > 1 else f"***@{dom}"
    if ("phone" in k or "mobile" in k) and len(cleaned) > 4:
        return f"{'*' * (len(cleaned) - 4)}{cleaned[-4:]}"
    if ("utr" in k or "account" in k) and len(cleaned) > 4:
        return f"{'*' * (len(cleaned) - 4)}{cleaned[-4:]}"
    if "upi" in k and "@" in cleaned:
        local, dom = cleaned.split("@", 1)
        return f"{local[:2]}***@{dom}" if len(local) > 2 else f"***@{dom}"
    if re.search(r"eyJ[A-Za-z0-9_\-]{10,}\.", cleaned):
        return "[REDACTED-JWT]"
    return cleaned[:240]


def sanitize_audit_metadata(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not raw or not isinstance(raw, dict):
        return {}
    clean: Dict[str, Any] = {}
    for k, v in raw.items():
        key_str = str(k).strip()[:64]
        key_lower = key_str.lower()
        if any(bad in key_lower for bad in _FORBIDDEN_META_KEYS):
            continue
        if v is None or isinstance(v, (bool, int, float)):
            clean[key_str] = v
        elif isinstance(v, str):
            clean[key_str] = _mask_sensitive_string(key_str, v)
        elif isinstance(v, list):
            clean[key_str] = [
                _mask_sensitive_string(key_str, str(item)) if isinstance(item, str) else item
                for item in v[:20]
            ]
        elif isinstance(v, dict):
            clean[key_str] = sanitize_audit_metadata(v)
        else:
            clean[key_str] = _mask_sensitive_string(key_str, str(v))
    return clean


class AuditService:
    """Append-only security & governance audit trail persisted to Supabase `audit_logs` and local JSONL fallback."""

    def __init__(self):
        self._lock = threading.Lock()
        self._entries: List[AuditLogEntry] = []
        self._load_local()

    def _load_local(self) -> None:
        if not AUDIT_LOG_FILE.exists():
            return
        try:
            loaded: List[AuditLogEntry] = []
            with open(AUDIT_LOG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                        if isinstance(row.get("created_at"), str):
                            row["created_at"] = datetime.fromisoformat(
                                row["created_at"].replace("Z", "+00:00")
                            )
                        loaded.append(AuditLogEntry(**row))
                    except Exception:
                        continue
            self._entries = loaded
        except Exception as exc:
            print(f"[AuditService] Could not load local audit log: {exc}")

    def _append_local(self, entry: AuditLogEntry) -> None:
        try:
            AUDIT_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            payload = entry.model_dump() if hasattr(entry, "model_dump") else entry.dict()
            payload["created_at"] = entry.created_at.isoformat()
            with open(AUDIT_LOG_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(payload, default=str) + "\n")
        except Exception as exc:
            print(f"[AuditService] Local append warning: {exc}")

    def record_event(
        self,
        *,
        actor_user_id: Optional[str],
        actor_role: str,
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        result: str = "SUCCESS",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AuditLogEntry:
        norm_role = (actor_role or "ANONYMOUS").strip().upper()
        if norm_role not in _ALLOWED_ROLES:
            norm_role = "SYSTEM"

        norm_result = (result or "SUCCESS").strip().upper()
        if norm_result not in _ALLOWED_RESULTS:
            norm_result = "SUCCESS"

        now = datetime.now(timezone.utc)
        entry = AuditLogEntry(
            id=str(uuid.uuid4()),
            actor_user_id=(actor_user_id or "anonymous").strip()[:120],
            actor_role=norm_role,
            action=action.strip().upper()[:80],
            resource_type=resource_type.strip().lower()[:60],
            resource_id=(str(resource_id)[:120] if resource_id is not None else None),
            result=norm_result,
            metadata=sanitize_audit_metadata(metadata),
            created_at=now,
        )

        with self._lock:
            self._entries.append(entry)
            self._append_local(entry)

        client = db_manager.admin_client
        if db_manager.is_connected and client:
            try:
                client.table("audit_logs").insert(
                    {
                        "id": entry.id,
                        "actor_user_id": entry.actor_user_id,
                        "actor_role": entry.actor_role,
                        "action": entry.action,
                        "resource_type": entry.resource_type,
                        "resource_id": entry.resource_id,
                        "result": entry.result,
                        "metadata": entry.metadata,
                        "created_at": entry.created_at.isoformat(),
                    }
                ).execute()
            except Exception as exc:
                # Never crash core flows if schema_migrations hasn't created audit_logs yet
                if "PGRST205" not in str(exc):
                    print(f"[AuditService] Supabase audit insert warning: {exc}")

        return entry

    def list_logs(
        self,
        *,
        action: str = "ALL",
        result_filter: str = "ALL",
        actor_role: str = "ALL",
        search: str = "",
        page: int = 1,
        page_size: int = 25,
    ) -> AuditLogListResponse:
        rows: Optional[List[AuditLogEntry]] = None
        storage_mode = "local_append_only"

        client = db_manager.admin_client
        if db_manager.is_connected and client:
            try:
                resp = (
                    client.table("audit_logs")
                    .select("*")
                    .order("created_at", desc=True)
                    .limit(1000)
                    .execute()
                )
                db_rows: List[AuditLogEntry] = []
                for r in resp.data or []:
                    row_copy = dict(r)
                    if isinstance(row_copy.get("created_at"), str):
                        row_copy["created_at"] = datetime.fromisoformat(
                            row_copy["created_at"].replace("Z", "+00:00")
                        )
                    db_rows.append(AuditLogEntry(**row_copy))
                rows = db_rows
                storage_mode = "supabase_postgresql"
            except Exception:
                rows = None

        if rows is None:
            with self._lock:
                rows = sorted(self._entries, key=lambda e: e.created_at, reverse=True)
        else:
            # Merge any recent local-only entries not yet replicated
            seen = {e.id for e in rows}
            with self._lock:
                for local_e in self._entries:
                    if local_e.id not in seen:
                        rows.append(local_e)
            rows.sort(key=lambda e: e.created_at, reverse=True)

        filtered = rows
        if action and action != "ALL":
            filtered = [e for e in filtered if e.action == action.upper()]
        if result_filter and result_filter != "ALL":
            filtered = [e for e in filtered if e.result == result_filter.upper()]
        if actor_role and actor_role != "ALL":
            filtered = [e for e in filtered if e.actor_role == actor_role.upper()]
        if search and search.strip():
            q = search.strip().lower()
            filtered = [
                e
                for e in filtered
                if q in e.action.lower()
                or q in e.actor_user_id.lower()
                or q in e.actor_role.lower()
                or q in e.resource_type.lower()
                or q in (e.resource_id or "").lower()
                or q in json.dumps(e.metadata).lower()
            ]

        total = len(filtered)
        total_pages = max(1, (total + page_size - 1) // page_size)
        safe_page = min(max(1, page), total_pages)
        start = (safe_page - 1) * page_size
        items = filtered[start : start + page_size]

        return AuditLogListResponse(
            items=items,
            total=total,
            page=safe_page,
            page_size=page_size,
            total_pages=total_pages,
            storage_mode=storage_mode,
        )


audit_service = AuditService()
