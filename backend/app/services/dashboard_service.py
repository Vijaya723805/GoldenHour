import uuid
import json
import re
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional
from app.schemas.dashboard import (
    FraudCaseSummary,
    FraudCaseDetail,
    DashboardStats,
    CaseStatus,
    CreateCaseRequest,
    ConfirmCaseDetailsRequest
)
from app.schemas.evidence import EvidenceItem, EvidenceCategory
from app.services.storage_service import storage_service
from app.db.supabase_client import db_manager

CASES_STORE_FILE = Path(__file__).resolve().parent.parent.parent / "uploads" / "cases_store.json"
GOLDEN_HOUR_SECONDS = 60 * 60  # R1.4: First 60 minutes after the incident


def parse_timestamp_to_utc_iso(
    ts_str: Optional[str] = None,
    date_str: Optional[str] = None,
    time_str: Optional[str] = None,
) -> Optional[str]:
    """
    Parses an ISO timestamp or extracted date+time strings into a canonical UTC ISO-8601 string ('...Z').
    Returns None if no valid timestamp is provided (never invents a timestamp).
    """
    candidates = []
    if ts_str and str(ts_str).strip():
        candidates.append(str(ts_str).strip())
    if date_str and time_str and str(date_str).strip() and str(time_str).strip():
        candidates.append(f"{str(date_str).strip()}, {str(time_str).strip()}")

    for raw in candidates:
        # Handle ISO strings (e.g., 2026-12-18T13:14:00Z or with offset or naive)
        try:
            iso_cand = raw.replace("Z", "+00:00")
            dt = datetime.fromisoformat(iso_cand)
            if dt.tzinfo is None:
                # Treat naive local timestamp as system local timezone -> convert to UTC
                local_tz = datetime.now().astimezone().tzinfo
                dt = dt.replace(tzinfo=local_tz)
            dt_utc = dt.astimezone(timezone.utc)
            return dt_utc.isoformat().replace("+00:00", "Z")
        except Exception:
            pass

        # Handle human-readable formats from screenshots (assumed local timezone)
        cleaned = re.sub(r"\s+", " ", raw.replace(" at ", ", ")).strip()
        formats = [
            "%d %b %Y, %I:%M %p",
            "%d %B %Y, %I:%M %p",
            "%d %b %Y, %I:%M:%S %p",
            "%d %B %Y, %I:%M:%S %p",
            "%d %b %Y %I:%M %p",
            "%d %b %Y, %H:%M",
            "%d %b %Y %H:%M",
            "%d/%m/%Y, %I:%M %p",
            "%d/%m/%Y, %I:%M:%S %p",
            "%d/%m/%Y %I:%M %p",
            "%d/%m/%Y, %H:%M",
            "%d/%m/%Y %H:%M",
            "%d-%m-%Y, %I:%M %p",
            "%d-%m-%Y %I:%M %p",
            "%d-%m-%Y, %H:%M",
            "%d-%m-%Y %H:%M",
            "%b %d, %Y, %I:%M %p",
            "%B %d, %Y, %I:%M %p",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
        ]
        for fmt in formats:
            try:
                dt = datetime.strptime(cleaned, fmt)
                local_tz = datetime.now().astimezone().tzinfo
                dt_utc = dt.replace(tzinfo=local_tz).astimezone(timezone.utc)
                return dt_utc.isoformat().replace("+00:00", "Z")
            except ValueError:
                continue

    return None


def compute_golden_hour_active(incident_timestamp_utc: Optional[str], confirmed: bool) -> bool:
    """Returns True only if confirmed incident timestamp is within the 60-minute Golden Hour."""
    if not incident_timestamp_utc or not confirmed:
        return False
    try:
        dt = datetime.fromisoformat(incident_timestamp_utc.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        elapsed = (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds()
        return 0 <= elapsed < GOLDEN_HOUR_SECONDS
    except Exception:
        return False


class DashboardService:
    def __init__(self):
        self._cases: Dict[str, FraudCaseDetail] = {}
        self._evidence: Dict[str, List[EvidenceItem]] = {}
        self._seed_demo_cases()
        self._load_from_disk()

    def _save_to_disk(self):
        try:
            CASES_STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
            cases_dict = {}
            for cid, c in self._cases.items():
                cd = c.dict() if hasattr(c, "dict") else c.model_dump()
                cases_dict[cid] = cd
            
            evidence_dict = {}
            for cid, ev_list in self._evidence.items():
                evidence_dict[cid] = [
                    (e.dict() if hasattr(e, "dict") else e.model_dump())
                    for e in ev_list
                ]

            payload = {
                "cases": cases_dict,
                "evidence": evidence_dict
            }
            with open(CASES_STORE_FILE, "w", encoding="utf-8") as f:
                json.dump(payload, f, default=str, indent=2)
        except Exception as e:
            print(f"[DashboardService] Could not persist cases: {e}")

    def _load_from_disk(self):
        try:
            if CASES_STORE_FILE.exists():
                with open(CASES_STORE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                raw_cases = data.get("cases", {})
                for cid, cdata in raw_cases.items():
                    if isinstance(cdata.get("created_at"), str):
                        cdata["created_at"] = datetime.fromisoformat(cdata["created_at"])
                    if isinstance(cdata.get("updated_at"), str):
                        cdata["updated_at"] = datetime.fromisoformat(cdata["updated_at"])
                    # Rebuild evidence items inside case
                    ev_items = []
                    for e in cdata.get("evidence_items", []):
                        if isinstance(e.get("created_at"), str):
                            e["created_at"] = datetime.fromisoformat(e["created_at"])
                        ev_items.append(EvidenceItem(**e))
                    cdata["evidence_items"] = ev_items
                    loaded_case = FraudCaseDetail(**cdata)
                    # Backfill UTC timestamp for seeded demo case_101 if loading legacy format
                    if cid == "case_101" and not loaded_case.incident_timestamp_utc:
                        now_utc = datetime.now(timezone.utc)
                        loaded_case.incident_timestamp_utc = (now_utc - timedelta(minutes=45)).isoformat().replace("+00:00", "Z")
                        loaded_case.incident_timestamp_confirmed = True
                    loaded_case.golden_hour_active = compute_golden_hour_active(
                        loaded_case.incident_timestamp_utc, loaded_case.incident_timestamp_confirmed
                    )
                    self._cases[cid] = loaded_case

                raw_ev = data.get("evidence", {})
                for cid, ev_list in raw_ev.items():
                    loaded_items = []
                    for e in ev_list:
                        if isinstance(e.get("created_at"), str):
                            e["created_at"] = datetime.fromisoformat(e["created_at"])
                        loaded_items.append(EvidenceItem(**e))
                    self._evidence[cid] = loaded_items
        except Exception as e:
            print(f"[DashboardService] Could not load persisted cases: {e}")

    def _database_client(self):
        if not db_manager.is_connected:
            return None
        if db_manager.admin_client is not None:
            return db_manager.admin_client
        raise RuntimeError(
            "SUPABASE_SERVICE_ROLE_KEY is required for case database persistence."
        )

    @staticmethod
    def _timestamp_string(value: Optional[datetime]) -> Optional[str]:
        return value.isoformat() if value else None

    def _case_database_row(self, case: FraudCaseDetail) -> Dict[str, Any]:
        incident_date = parse_timestamp_to_utc_iso(
            ts_str=case.incident_timestamp_utc or case.incident_date
        )
        status_value = (
            case.status.value
            if isinstance(case.status, CaseStatus)
            else str(case.status)
        )
        return {
            "id": case.id,
            "case_number": case.case_number,
            "victim_id": case.victim_id,
            "title": case.title,
            "fraud_category": case.fraud_category,
            "fraud_description": case.fraud_description,
            "incident_date": incident_date,
            "transaction_id_utr": case.transaction_id_utr,
            "amount_lost": case.amount_lost,
            "beneficiary_upi_id": case.beneficiary_upi_id,
            "beneficiary_bank": case.beneficiary_bank,
            "beneficiary_name": case.beneficiary_name,
            "sender_upi_id": case.sender_upi_id,
            "fraudster_phone": case.fraudster_phone,
            "app_used": case.app_used,
            "preferred_language": case.preferred_language,
            "contact_phone": case.contact_phone,
            "contact_email": case.contact_email,
            "transaction_date": case.transaction_date,
            "transaction_time": case.transaction_time,
            "incident_timestamp_utc": case.incident_timestamp_utc,
            "incident_timestamp_confirmed": case.incident_timestamp_confirmed,
            "extraction_confirmed": case.extraction_confirmed,
            "complaint_pack_generation_ms": (
                int(round(case.complaint_pack_generation_ms))
                if case.complaint_pack_generation_ms is not None
                else None
            ),
            "complaint_pack_generated_at": case.complaint_pack_generated_at,
            "status": status_value,
            "golden_hour_active": case.golden_hour_active,
            "evidence_count": case.evidence_count,
            "created_at": self._timestamp_string(case.created_at),
            "updated_at": self._timestamp_string(case.updated_at),
        }

    def _evidence_database_row(
        self,
        case: FraudCaseDetail,
        item: EvidenceItem,
        storage_path: Optional[str] = None,
        storage_location: Optional[str] = None,
    ) -> Dict[str, Any]:
        category = (
            item.category.value
            if isinstance(item.category, EvidenceCategory)
            else str(item.category)
        )
        return {
            "id": item.id,
            "case_id": item.case_id,
            "victim_id": case.victim_id,
            "file_name": item.file_name,
            "sanitized_file_name": item.sanitized_file_name,
            "file_size_bytes": item.file_size_bytes,
            "content_type": item.content_type,
            "category": category,
            "description": item.description,
            "storage_location": storage_location or item.storage_location,
            "storage_path": storage_path or item.storage_path,
            "created_at": self._timestamp_string(item.created_at),
        }

    def _case_from_database_row(
        self,
        row: Dict[str, Any],
        evidence_rows: Optional[List[Dict[str, Any]]] = None,
    ) -> FraudCaseDetail:
        evidence_items = []
        for evidence_row in evidence_rows or []:
            item_data = dict(evidence_row)
            if isinstance(item_data.get("created_at"), str):
                item_data["created_at"] = datetime.fromisoformat(
                    item_data["created_at"].replace("Z", "+00:00")
                )
            item_data["has_preview"] = True
            evidence_items.append(EvidenceItem(**item_data))

        case_data = dict(row)
        for field in ("created_at", "updated_at"):
            if isinstance(case_data.get(field), str):
                case_data[field] = datetime.fromisoformat(
                    case_data[field].replace("Z", "+00:00")
                )
        case_data["evidence_items"] = evidence_items
        case_data["evidence_count"] = (
            len(evidence_items)
            if evidence_rows is not None
            else int(case_data.get("evidence_count") or 0)
        )
        case = FraudCaseDetail(**case_data)
        case.golden_hour_active = compute_golden_hour_active(
            case.incident_timestamp_utc, case.incident_timestamp_confirmed
        )
        self._cases[case.id] = case
        if evidence_rows is not None:
            self._evidence[case.id] = evidence_items
        return case

    def _persist_case(self, case: FraudCaseDetail) -> None:
        client = self._database_client()
        if client is not None:
            row = self._case_database_row(case)
            try:
                client.table("fraud_cases").upsert(row, on_conflict="id").execute()
            except Exception as exc:
                if "PGRST204" in str(exc):
                    fallback_row = {
                        k: v
                        for k, v in row.items()
                        if k not in ("is_sample_data", "app_used", "sender_upi_id", "beneficiary_name", "extraction_confirmed")
                    }
                    client.table("fraud_cases").upsert(fallback_row, on_conflict="id").execute()
                else:
                    raise

    def _persist_case_evidence(
        self,
        client: Any,
        case: FraudCaseDetail,
        evidence_items: List[EvidenceItem],
        metadata_by_id: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> None:
        if not evidence_items:
            return
        metadata_by_id = metadata_by_id or {}
        rows = []
        for item in evidence_items:
            metadata = metadata_by_id.get(item.id, {})
            rows.append(
                self._evidence_database_row(
                    case,
                    item,
                    storage_path=metadata.get("storage_path"),
                    storage_location=metadata.get("storage_location"),
                )
            )
        client.table("evidence_files").upsert(rows, on_conflict="id").execute()

    def _get_database_cases(
        self, victim_id: str, limit: Optional[int] = None
    ) -> Optional[List[FraudCaseDetail]]:
        client = self._database_client()
        if client is None:
            return None
        query = (
            client.table("fraud_cases")
            .select("*")
            .eq("victim_id", victim_id)
            .order("created_at", desc=True)
        )
        if limit is not None:
            query = query.limit(limit)
        result = query.execute()
        return [self._case_from_database_row(row) for row in (result.data or [])]

    def _get_database_evidence(
        self, client: Any, case_id: str, victim_id: str
    ) -> List[Dict[str, Any]]:
        result = (
            client.table("evidence_files")
            .select("*")
            .eq("case_id", case_id)
            .eq("victim_id", victim_id)
            .order("created_at")
            .execute()
        )
        return result.data or []


    def _seed_demo_cases(self):
        """Seeds realistic fictional fraud cases and digital evidence for hackathon testing."""
        now = datetime.now()
        now_utc = datetime.now(timezone.utc)

        # Demo Case 101 (45 minutes into 60-minute Golden Hour)
        c101_utc = (now_utc - timedelta(minutes=45)).isoformat().replace("+00:00", "Z")
        c101_local = now - timedelta(minutes=45)
        case_101 = FraudCaseDetail(
            id="case_101",
            case_number="GH-2024-8912",
            victim_id="user_demo_772",
            title="Unauthorized PhonePe Transfer via Fake Electricity Bill Link",
            fraud_category="PHISHING_PAYMENT_LINK",
            fraud_description="Received an urgent SMS claiming my home electricity power would be disconnected at 9:30 PM tonight unless bill was cleared. Clicked the APK link which opened a payment gateway screen asking for a verification transfer of Rs 24,500.",
            incident_date=c101_utc,
            transaction_date=c101_local.strftime("%d %b %Y"),
            transaction_time=c101_local.strftime("%I:%M %p"),
            incident_timestamp_utc=c101_utc,
            incident_timestamp_confirmed=True,
            extraction_confirmed=True,
            app_used="PhonePe",
            sender_upi_id="victim.user@okaxis",
            beneficiary_name="Electricity Power Clearances",
            transaction_id_utr="412890563412",
            amount_lost=24500.0,
            beneficiary_upi_id="rewards.claim77@ybl",
            beneficiary_bank="YES BANK",
            status=CaseStatus.REVIEW_PENDING,
            created_at=now - timedelta(minutes=45),
            updated_at=now - timedelta(minutes=10),
            golden_hour_active=True,
            evidence_count=2,
            preferred_language="en",
            contact_phone="+919876543210",
            contact_email="victim.demo@goldenhour.in",
            evidence_items=[]
        )

        ev_1 = EvidenceItem(
            id="ev_101_1",
            case_id="case_101",
            file_name="phonepe_payment_receipt_24500.png",
            sanitized_file_name="ev_101_phonepe_receipt.png",
            file_size_bytes=425120,
            content_type="image/png",
            category=EvidenceCategory.UPI_RECEIPT,
            description="Screenshot showing successful transfer of Rs. 24,500 to rewards.claim77@ybl with UTR 412890563412",
            storage_location="private_vault",
            storage_path="uploads/case_101/ev_101_phonepe_receipt.png",
            created_at=now - timedelta(minutes=40),
            has_preview=True
        )

        ev_2 = EvidenceItem(
            id="ev_101_2",
            case_id="case_101",
            file_name="electricity_threat_sms.png",
            sanitized_file_name="ev_102_sms_threat.png",
            file_size_bytes=312480,
            content_type="image/png",
            category=EvidenceCategory.SMS_ALERT,
            description="Phishing SMS from sender claiming to be State Electricity Board",
            storage_location="private_vault",
            storage_path="uploads/case_101/ev_102_sms_threat.png",
            created_at=now - timedelta(minutes=38),
            has_preview=True
        )

        case_101.evidence_items = [ev_1, ev_2]
        self._cases["case_101"] = case_101
        self._evidence["case_101"] = [ev_1, ev_2]

        # Demo Case 102
        c102_utc = (now_utc - timedelta(days=2)).isoformat().replace("+00:00", "Z")
        case_102 = FraudCaseDetail(
            id="case_102",
            case_number="GH-2024-7621",
            victim_id="user_demo_772",
            title="OLX Advance Shipping Fee Scam via Fake QR Code",
            fraud_category="FAKE_QR_SCAM",
            fraud_description="Buyer on OLX agreed to buy furniture and sent a QR code stating 'Scan to receive payment'. Scanning the code debited Rs 15,000 from my account instead.",
            incident_date=c102_utc,
            incident_timestamp_utc=c102_utc,
            incident_timestamp_confirmed=True,
            extraction_confirmed=True,
            transaction_id_utr="412988129034",
            amount_lost=15000.0,
            beneficiary_upi_id="merchantpay.secure@okaxis",
            beneficiary_bank="Axis Bank",
            status=CaseStatus.LIEN_REQUESTED,
            created_at=now - timedelta(days=2),
            updated_at=now - timedelta(days=1),
            golden_hour_active=False,
            evidence_count=1,
            preferred_language="en",
            contact_phone="+919876543210",
            contact_email="victim.demo@goldenhour.in",
            evidence_items=[]
        )

        ev_3 = EvidenceItem(
            id="ev_102_1",
            case_id="case_102",
            file_name="fake_qr_code_whatsapp.jpg",
            sanitized_file_name="ev_103_olx_qr.jpg",
            file_size_bytes=289400,
            content_type="image/jpeg",
            category=EvidenceCategory.WHATSAPP_CHAT,
            description="WhatsApp chat where fraudster sent 'Scan to Receive Money' QR image",
            storage_location="private_vault",
            storage_path="uploads/case_102/ev_103_olx_qr.jpg",
            created_at=now - timedelta(days=2),
            has_preview=True
        )
        case_102.evidence_items = [ev_3]
        self._cases["case_102"] = case_102
        self._evidence["case_102"] = [ev_3]

        # Demo Case 103
        case_103 = FraudCaseDetail(
            id="case_103",
            case_number="GH-2024-6410",
            victim_id="user_demo_772",
            title="Bank Official Impersonation & APK Remote Access",
            fraud_category="BANK_OR_OFFICIAL_IMPERSONATION",
            fraud_description="Caller posed as bank credit card department offering reward points. Guided me to install AnyDesk support tool.",
            incident_date=(now - timedelta(days=5)).isoformat(),
            transaction_id_utr="411092837411",
            amount_lost=48000.0,
            beneficiary_upi_id="fastclearance@icici",
            beneficiary_bank="ICICI Bank",
            status=CaseStatus.SUBMITTED_TO_CYBER_CELL,
            created_at=now - timedelta(days=5),
            updated_at=now - timedelta(days=4),
            golden_hour_active=False,
            evidence_count=1,
            preferred_language="en",
            evidence_items=[]
        )
        self._cases["case_103"] = case_103
        self._evidence["case_103"] = []

        # Demo Case 104
        case_104 = FraudCaseDetail(
            id="case_104",
            case_number="GH-2024-5109",
            victim_id="user_demo_772",
            title="Lottery Scratch Card Reward Scam on WhatsApp",
            fraud_category="LOTTERY_REWARD_SCAM",
            fraud_description="Received scratch card image winning 25,000. Asked for 9,500 advance processing tax.",
            incident_date=(now - timedelta(days=12)).isoformat(),
            transaction_id_utr="410293847291",
            amount_lost=9500.0,
            beneficiary_upi_id="giftclaim99@paytm",
            beneficiary_bank="Paytm Payments Bank",
            status=CaseStatus.RECOVERED,
            created_at=now - timedelta(days=12),
            updated_at=now - timedelta(days=9),
            golden_hour_active=False,
            evidence_count=1,
            preferred_language="en",
            evidence_items=[]
        )
        self._cases["case_104"] = case_104
        self._evidence["case_104"] = []

    def _refresh_golden_hour(self, case: FraudCaseDetail) -> None:
        if case.incident_timestamp_utc and case.incident_timestamp_confirmed:
            case.golden_hour_active = compute_golden_hour_active(
                case.incident_timestamp_utc, case.incident_timestamp_confirmed
            )

    def get_user_stats(self, victim_id: str) -> DashboardStats:
        database_cases = self._get_database_cases(victim_id)
        user_cases = database_cases if database_cases is not None else [
            c for c in self._cases.values() if c.victim_id == victim_id
        ]
        for c in user_cases:
            self._refresh_golden_hour(c)
        total_cases = len(user_cases)
        cases_in_prep = len([c for c in user_cases if c.status in [CaseStatus.DRAFT, CaseStatus.IN_PREPARATION, CaseStatus.REVIEW_PENDING]])
        submitted = len([c for c in user_cases if c.status in [CaseStatus.APPROVED, CaseStatus.LIEN_REQUESTED, CaseStatus.SUBMITTED_TO_CYBER_CELL, CaseStatus.RECOVERED, CaseStatus.CLOSED]])
        amount_lost = sum(c.amount_lost for c in user_cases)
        amount_recovered = sum(c.amount_lost for c in user_cases if c.status == CaseStatus.RECOVERED)
        active_golden = len([c for c in user_cases if c.golden_hour_active])

        return DashboardStats(
            total_cases=total_cases,
            cases_in_preparation=cases_in_prep,
            submitted_complaints=submitted,
            total_amount_defrauded=amount_lost,
            total_amount_recovered=amount_recovered,
            active_golden_hour_cases=active_golden
        )

    def get_recent_cases(self, victim_id: str, limit: int = 50) -> List[FraudCaseSummary]:
        database_cases = self._get_database_cases(victim_id, limit=limit)
        user_cases = database_cases if database_cases is not None else [
            c for c in self._cases.values() if c.victim_id == victim_id
        ]
        for c in user_cases:
            self._refresh_golden_hour(c)
        user_cases.sort(key=lambda c: c.created_at, reverse=True)
        return user_cases[:limit]

    def case_exists(self, case_id: str) -> bool:
        client = self._database_client()
        if client is not None:
            try:
                res = (
                    client.table("fraud_cases")
                    .select("id")
                    .eq("id", case_id)
                    .limit(1)
                    .execute()
                )
                if res.data:
                    return True
            except Exception:
                pass
        return case_id in self._cases

    def get_case_detail(self, case_id: str, victim_id: str) -> Optional[FraudCaseDetail]:
        client = self._database_client()
        if client is not None:
            result = (
                client.table("fraud_cases")
                .select("*")
                .eq("id", case_id)
                .eq("victim_id", victim_id)
                .limit(1)
                .execute()
            )
            if not result.data:
                return None
            evidence_rows = self._get_database_evidence(client, case_id, victim_id)
            return self._case_from_database_row(result.data[0], evidence_rows)

        case = self._cases.get(case_id)
        if not case:
            return None
        # Strict ownership isolation across all accounts
        if case.victim_id != victim_id:
            return None
        self._refresh_golden_hour(case)
        # Sync latest evidence items
        case.evidence_items = self._evidence.get(case_id, [])
        case.evidence_count = len(case.evidence_items)
        return case

    def create_case(self, victim_id: str, req: CreateCaseRequest) -> FraudCaseDetail:
        case_id = f"case_{uuid.uuid4().hex[:8]}"
        case_number = f"GH-{datetime.now().year}-{str(uuid.uuid4().int)[:4]}"
        now = datetime.now()

        attached_evidence: List[EvidenceItem] = []
        evidence_metadata: Dict[str, Dict[str, Any]] = {}
        if req.evidence_ids:
            for evid in req.evidence_ids:
                meta = storage_service.get_evidence_meta(evid)
                if meta:
                    evidence_metadata[evid] = meta
                    cat = meta.get("category") or EvidenceCategory.UPI_RECEIPT
                    if isinstance(cat, str):
                        try:
                            cat = EvidenceCategory(cat)
                        except Exception:
                            cat = EvidenceCategory.OTHER
                    ev_item = EvidenceItem(
                        id=evid,
                        case_id=case_id,
                        file_name=meta.get("original_filename", "evidence.png"),
                        sanitized_file_name=meta.get("sanitized_filename", f"{evid}.png"),
                        file_size_bytes=meta.get("file_size", 0),
                        content_type=meta.get("content_type", "image/png"),
                        category=cat,
                        description=f"Evidence for case {case_number}",
                        storage_location=meta.get("storage_location", "private_vault"),
                        storage_path=meta.get("local_path", meta.get("storage_path", "")),
                        created_at=now,
                        has_preview=True
                    )
                    attached_evidence.append(ev_item)

        resolved_utc = parse_timestamp_to_utc_iso(
            ts_str=req.incident_timestamp_utc or req.incident_date,
            date_str=req.transaction_date,
            time_str=req.transaction_time,
        )
        # R1.4: Only mark confirmed when explicitly confirmed by user (never invent timestamp)
        ts_confirmed = bool(resolved_utc and req.incident_timestamp_confirmed)
        golden_active = compute_golden_hour_active(resolved_utc, ts_confirmed)

        new_case = FraudCaseDetail(
            id=case_id,
            case_number=case_number,
            victim_id=victim_id,
            title=req.title,
            fraud_category=req.fraud_category,
            fraud_description=req.fraud_description,
            incident_date=resolved_utc or req.incident_date,
            transaction_date=req.transaction_date,
            transaction_time=req.transaction_time,
            incident_timestamp_utc=resolved_utc,
            incident_timestamp_confirmed=ts_confirmed,
            extraction_confirmed=req.extraction_confirmed,
            transaction_id_utr=req.transaction_id_utr,
            amount_lost=req.amount_lost,
            beneficiary_upi_id=req.beneficiary_upi_id,
            beneficiary_bank=req.beneficiary_bank,
            beneficiary_name=req.beneficiary_name,
            sender_upi_id=req.sender_upi_id,
            app_used=req.app_used,
            preferred_language=req.preferred_language,
            contact_phone=req.contact_phone,
            contact_email=req.contact_email,
            fraudster_phone=req.fraudster_phone,
            status=CaseStatus.REVIEW_PENDING,
            created_at=now,
            updated_at=now,
            golden_hour_active=golden_active,
            evidence_count=len(attached_evidence),
            evidence_items=attached_evidence
        )

        client = self._database_client()
        if client is not None:
            case_inserted = False
            try:
                row_data = self._case_database_row(new_case)
                try:
                    client.table("fraud_cases").insert(row_data).execute()
                except Exception as col_err:
                    if "PGRST204" in str(col_err) or "schema cache" in str(col_err):
                        for opt_col in ("app_used", "sender_upi_id", "beneficiary_name", "extraction_confirmed"):
                            row_data.pop(opt_col, None)
                        client.table("fraud_cases").insert(row_data).execute()
                    else:
                        raise
                case_inserted = True
                self._persist_case_evidence(
                    client, new_case, attached_evidence, evidence_metadata
                )
            except Exception:
                if case_inserted:
                    try:
                        (
                            client.table("fraud_cases")
                            .delete()
                            .eq("id", case_id)
                            .eq("victim_id", victim_id)
                            .execute()
                        )
                    except Exception as rollback_error:
                        print(
                            f"[DashboardService] Could not roll back incomplete case "
                            f"{case_id}: {rollback_error}"
                        )
                raise

        self._cases[case_id] = new_case
        self._evidence[case_id] = attached_evidence
        self._save_to_disk()
        return new_case

    def confirm_case_details(
        self, case_id: str, victim_id: str, req: ConfirmCaseDetailsRequest
    ) -> Optional[FraudCaseDetail]:
        case = self.get_case_detail(case_id, victim_id)
        if not case:
            return None

        if req.transaction_id_utr is not None:
            case.transaction_id_utr = req.transaction_id_utr.strip() or None
        if req.amount_lost is not None:
            case.amount_lost = float(req.amount_lost)
        if req.transaction_date is not None:
            case.transaction_date = req.transaction_date.strip() or None
        if req.transaction_time is not None:
            case.transaction_time = req.transaction_time.strip() or None
        if req.beneficiary_upi_id is not None:
            case.beneficiary_upi_id = req.beneficiary_upi_id.strip() or None
        if req.beneficiary_bank is not None:
            case.beneficiary_bank = req.beneficiary_bank.strip() or None

        if req.incident_timestamp_utc is not None:
            parsed = parse_timestamp_to_utc_iso(ts_str=req.incident_timestamp_utc)
            if not parsed:
                raise ValueError("Invalid incident_timestamp_utc format; expected ISO-8601 timestamp.")
            case.incident_timestamp_utc = parsed
            case.incident_date = parsed
            case.incident_timestamp_confirmed = True if req.incident_timestamp_confirmed is None else bool(req.incident_timestamp_confirmed)
        elif req.incident_timestamp_confirmed is not None:
            if req.incident_timestamp_confirmed and not case.incident_timestamp_utc:
                parsed = parse_timestamp_to_utc_iso(
                    ts_str=case.incident_date,
                    date_str=case.transaction_date,
                    time_str=case.transaction_time,
                )
                if parsed:
                    case.incident_timestamp_utc = parsed
            case.incident_timestamp_confirmed = bool(req.incident_timestamp_confirmed and case.incident_timestamp_utc)

        if req.extraction_confirmed is not None:
            case.extraction_confirmed = req.extraction_confirmed

        case.golden_hour_active = compute_golden_hour_active(
            case.incident_timestamp_utc, case.incident_timestamp_confirmed
        )
        case.updated_at = datetime.now()
        self._persist_case(case)
        self._save_to_disk()
        return case

    def record_complaint_pack_generation(self, case_id: str, generation_ms: float, generated_at_iso: str) -> None:
        case = self._cases.get(case_id)
        if case:
            case.complaint_pack_generation_ms = round(generation_ms, 2)
            case.complaint_pack_generated_at = generated_at_iso
            case.updated_at = datetime.now()
            self._persist_case(case)
            self._save_to_disk()
        else:
            client = self._database_client()
            if client is not None:
                (
                    client.table("fraud_cases")
                    .update({
                        "complaint_pack_generation_ms": int(round(generation_ms)),
                        "complaint_pack_generated_at": generated_at_iso,
                        "updated_at": datetime.now().isoformat(),
                    })
                    .eq("id", case_id)
                    .execute()
                )

    def add_evidence(
        self,
        case_id: str,
        victim_id: str,
        upload_meta: Dict[str, Any],
        category: EvidenceCategory,
        description: Optional[str] = None
    ) -> EvidenceItem:
        case = self.get_case_detail(case_id, victim_id)
        if not case:
            raise ValueError(f"Fraud case '{case_id}' not found or access denied.")

        ev_id = upload_meta.get("evidence_id", str(uuid.uuid4()))
        item = EvidenceItem(
            id=ev_id,
            case_id=case_id,
            file_name=upload_meta.get("original_filename", "evidence.png"),
            sanitized_file_name=upload_meta.get("sanitized_filename", f"{ev_id}.png"),
            file_size_bytes=upload_meta.get("file_size", 0),
            content_type=upload_meta.get("content_type", "image/png"),
            category=category,
            description=description,
            storage_location=upload_meta.get("storage_location", "private_vault"),
            storage_path=upload_meta.get("local_path", upload_meta.get("storage_path", "")),
            created_at=datetime.now(),
            has_preview=True
        )

        if case_id not in self._evidence:
            self._evidence[case_id] = []

        self._evidence[case_id].append(item)
        case.evidence_items = self._evidence[case_id]
        case.evidence_count = len(case.evidence_items)
        case.updated_at = datetime.now()
        client = self._database_client()
        if client is not None:
            self._persist_case_evidence(
                client, case, [item], {item.id: upload_meta}
            )
        self._persist_case(case)
        self._save_to_disk()

        return item

    def get_case_evidence(self, case_id: str, victim_id: str) -> List[EvidenceItem]:
        case = self.get_case_detail(case_id, victim_id)
        if not case:
            raise ValueError(f"Fraud case '{case_id}' not found or access denied.")
        return self._evidence.get(case_id, [])

    def delete_evidence(self, case_id: str, evidence_id: str, victim_id: str) -> bool:
        case = self.get_case_detail(case_id, victim_id)
        if not case:
            raise ValueError(f"Fraud case '{case_id}' not found or access denied.")

        evidence_list = self._evidence.get(case_id, [])
        target_item = None
        for ev in evidence_list:
            if ev.id == evidence_id:
                target_item = ev
                break

        if not target_item:
            return False

        client = self._database_client()
        if client is not None:
            (
                client.table("evidence_files")
                .delete()
                .eq("id", evidence_id)
                .eq("case_id", case_id)
                .eq("victim_id", victim_id)
                .execute()
            )

        # Delete physical file from storage
        storage_service.delete_evidence_file(
            local_path=target_item.storage_path,
            storage_path=target_item.storage_path
        )

        # Remove from in-memory list
        self._evidence[case_id] = [ev for ev in evidence_list if ev.id != evidence_id]
        case.evidence_items = self._evidence[case_id]
        case.evidence_count = len(case.evidence_items)
        case.updated_at = datetime.now()
        self._persist_case(case)
        self._save_to_disk()
        return True


dashboard_service = DashboardService()
