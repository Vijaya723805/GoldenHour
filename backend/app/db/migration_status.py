import hashlib
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from app.core.config import settings
from app.db.supabase_client import db_manager

MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "supabase" / "migrations"

CORE_TABLES = [
    "profiles",
    "fraud_cases",
    "evidence_files",
    "evidence_extractions",
    "complaint_bundles",
    "case_tracking",
    "case_checklist_items",
    "case_timeline_events",
    "case_follow_up_notes",
]

RBAC_ASSISTANCE_R3_TABLES = [
    "assistance_requests",
    "assistance_proposals",
    "assistance_messages",
    "r3_pattern_clusters",
    "r3_awareness_alerts",
]

MIGRATION_TRACKING_TABLES = ["schema_migrations"]

R4_SECURITY_TABLES = ["audit_logs"]

REQUIRED_TABLES = CORE_TABLES + RBAC_ASSISTANCE_R3_TABLES + MIGRATION_TRACKING_TABLES + R4_SECURITY_TABLES

REQUIRED_COLUMNS: Dict[str, List[str]] = {
    "profiles": [
        "role",
        "helper_status",
        "is_active",
        "helper_organization",
        "helper_specialization",
        "helper_bio",
        "approved_at",
        "approved_by",
    ],
    "fraud_cases": ["is_sample_data"],
}

REQUIRED_RPCS = ["accept_assistance_request"]

_STATUS_CACHE: Dict[str, Any] = {"timestamp": 0.0, "data": None}
_CACHE_TTL_SECONDS = 15.0


def extract_supabase_project_ref(supabase_url: Optional[str] = None) -> Optional[str]:
    url = (supabase_url or settings.SUPABASE_URL or "").strip()
    if not url:
        return None
    parsed = urlparse(url)
    host = parsed.netloc or ""
    if ".supabase.co" in host:
        return host.split(".", 1)[0]
    return None


def list_local_migrations() -> List[Dict[str, str]]:
    if not MIGRATIONS_DIR.exists():
        return []
    files = sorted(p for p in MIGRATIONS_DIR.glob("*.sql") if p.is_file())
    migrations: List[Dict[str, str]] = []
    for path in files:
        content = path.read_text(encoding="utf-8")
        checksum = hashlib.sha256(content.encode("utf-8")).hexdigest()
        version = path.stem.split("_", 1)[0]
        migrations.append(
            {
                "version": version,
                "filename": path.name,
                "path": str(path),
                "checksum": checksum,
            }
        )
    return migrations


def _is_missing_relation_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return (
        "pgrst205" in msg
        or "42p01" in msg
        or "could not find the table" in msg
        or "does not exist" in msg
    )


def _is_missing_column_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return (
        "pgrst204" in msg
        or "42703" in msg
        or "could not find the" in msg
        or "column" in msg and "does not exist" in msg
    )


def _is_missing_rpc_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return (
        "pgrst202" in msg
        or "42883" in msg
        or "could not find the function" in msg
    )


def _check_table_exists(client: Any, table_name: str) -> Dict[str, Any]:
    try:
        client.table(table_name).select("*", count="exact").limit(0).execute()
        return {"exists": True, "error": None}
    except Exception as exc:
        if _is_missing_relation_error(exc):
            return {"exists": False, "error": None}
        return {"exists": False, "error": str(exc)}


def _check_columns_exist(client: Any, table_name: str, columns: List[str]) -> Dict[str, Any]:
    missing: List[str] = []
    errors: List[str] = []
    col_list = ",".join(columns)
    try:
        client.table(table_name).select(col_list).limit(0).execute()
        return {"missing": [], "errors": []}
    except Exception as exc:
        if _is_missing_relation_error(exc):
            return {"missing": list(columns), "errors": []}
        if not _is_missing_column_error(exc):
            return {"missing": [], "errors": [f"{table_name}: {exc}"]}

    for col in columns:
        try:
            client.table(table_name).select(col).limit(0).execute()
        except Exception as col_exc:
            if _is_missing_column_error(col_exc) or _is_missing_relation_error(col_exc):
                missing.append(col)
            else:
                errors.append(f"{table_name}.{col}: {col_exc}")
    return {"missing": missing, "errors": errors}


def _check_rpc_exists(client: Any, rpc_name: str) -> Dict[str, Any]:
    if rpc_name == "accept_assistance_request":
        params = {
            "p_request_id": "__migration_probe__",
            "p_helper_id": "00000000-0000-0000-0000-000000000000",
        }
    else:
        params = {}
    try:
        client.rpc(rpc_name, params).execute()
        return {"exists": True, "error": None}
    except Exception as exc:
        if _is_missing_rpc_error(exc):
            return {"exists": False, "error": None}
        msg = str(exc).lower()
        # Function compiled and executed guard check (expected rejection on dummy UUID)
        if any(
            token in msg
            for token in (
                "42501",
                "p0002",
                "23505",
                "22023",
                "helper account is not approved",
                "assistance request not found",
            )
        ):
            return {"exists": True, "error": None}
        return {"exists": False, "error": str(exc)}


def get_migration_status(force_refresh: bool = False) -> Dict[str, Any]:
    now = time.time()
    if (
        not force_refresh
        and _STATUS_CACHE["data"] is not None
        and (now - _STATUS_CACHE["timestamp"]) < _CACHE_TTL_SECONDS
    ):
        return _STATUS_CACHE["data"]

    local_migrations = list_local_migrations()
    client = db_manager.admin_client or db_manager.client
    project_ref = extract_supabase_project_ref()
    has_ddl_credentials = bool(
        (settings.SUPABASE_ACCESS_TOKEN or "").strip()
        or (settings.SUPABASE_DB_URL or "").strip()
        or (settings.DATABASE_URL or "").strip()
    )

    if not db_manager.is_connected or client is None:
        result = {
            "status": "offline",
            "connected": False,
            "project_ref": project_ref,
            "migrations_dir": str(MIGRATIONS_DIR),
            "ddl_credentials_configured": has_ddl_credentials,
            "local_migrations": [m["filename"] for m in local_migrations],
            "applied_migrations": [],
            "pending_migrations": [m["filename"] for m in local_migrations],
            "checksum_mismatches": [],
            "existing_tables": [],
            "missing_tables": list(REQUIRED_TABLES),
            "missing_columns": dict(REQUIRED_COLUMNS),
            "missing_rpcs": list(REQUIRED_RPCS),
            "errors": ["Supabase client is not connected (check SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY)."],
        }
        _STATUS_CACHE.update({"timestamp": now, "data": result})
        return result

    existing_tables: List[str] = []
    missing_tables: List[str] = []
    errors: List[str] = []

    for table in REQUIRED_TABLES:
        check = _check_table_exists(client, table)
        if check["exists"]:
            existing_tables.append(table)
        else:
            missing_tables.append(table)
        if check["error"]:
            errors.append(f"Table check `{table}`: {check['error']}")

    missing_columns: Dict[str, List[str]] = {}
    for table, cols in REQUIRED_COLUMNS.items():
        if table in missing_tables:
            missing_columns[table] = list(cols)
            continue
        col_check = _check_columns_exist(client, table, cols)
        if col_check["missing"]:
            missing_columns[table] = col_check["missing"]
        errors.extend(col_check["errors"])

    missing_rpcs: List[str] = []
    for rpc_name in REQUIRED_RPCS:
        rpc_check = _check_rpc_exists(client, rpc_name)
        if not rpc_check["exists"]:
            missing_rpcs.append(rpc_name)
        if rpc_check["error"]:
            errors.append(f"RPC check `{rpc_name}`: {rpc_check['error']}")

    applied_rows: List[Dict[str, Any]] = []
    applied_by_version: Dict[str, Dict[str, Any]] = {}
    if "schema_migrations" in existing_tables:
        try:
            resp = (
                client.table("schema_migrations")
                .select("version, filename, checksum, applied_at")
                .order("version")
                .execute()
            )
            applied_rows = resp.data or []
            applied_by_version = {row["version"]: row for row in applied_rows if row.get("version")}
        except Exception as exc:
            errors.append(f"Failed reading schema_migrations: {exc}")

    pending_migrations: List[str] = []
    checksum_mismatches: List[Dict[str, str]] = []
    for mig in local_migrations:
        recorded = applied_by_version.get(mig["version"])
        if not recorded:
            pending_migrations.append(mig["filename"])
        elif recorded.get("checksum") and recorded["checksum"] != mig["checksum"]:
            checksum_mismatches.append(
                {
                    "version": mig["version"],
                    "filename": mig["filename"],
                    "recorded_checksum": recorded["checksum"],
                    "local_checksum": mig["checksum"],
                }
            )

    if errors:
        status = "error"
    elif checksum_mismatches:
        status = "checksum_mismatch"
    elif pending_migrations or missing_tables or missing_columns or missing_rpcs:
        status = "pending"
    else:
        status = "up_to_date"

    result = {
        "status": status,
        "connected": True,
        "project_ref": project_ref,
        "migrations_dir": str(MIGRATIONS_DIR),
        "ddl_credentials_configured": has_ddl_credentials,
        "local_migrations": [m["filename"] for m in local_migrations],
        "applied_migrations": [
            {
                "version": row.get("version"),
                "filename": row.get("filename"),
                "applied_at": row.get("applied_at"),
            }
            for row in applied_rows
        ],
        "pending_migrations": pending_migrations,
        "checksum_mismatches": checksum_mismatches,
        "existing_tables": existing_tables,
        "missing_tables": missing_tables,
        "missing_columns": missing_columns,
        "missing_rpcs": missing_rpcs,
        "errors": errors,
    }
    _STATUS_CACHE.update({"timestamp": now, "data": result})
    return result


def clear_migration_status_cache() -> None:
    _STATUS_CACHE.update({"timestamp": 0.0, "data": None})
