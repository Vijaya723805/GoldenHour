import uuid
import json
from urllib.parse import quote
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Optional, Any

from app.core.config import settings
from app.schemas.auth import UserProfile
from app.schemas.case_tracking import (
    ActionStage,
    TrackingStatus,
    ComplaintStatus,
    StatusHistoryItem,
    EmergencyChecklistItem,
    TimelineEvent,
    FollowUpNote,
    OfficialLinkItem,
    ReadyDocumentItem,
    FollowUpInfo,
    BankEmailDraft,
    ActiveStepSlaStatus,
    ReminderSummaryResponse,
    SendBankEmailRequest,
    CaseTrackingDetail,
    EmergencyDashboardData
)
from app.services.dashboard_service import dashboard_service
from app.services.auth_service import auth_service
from app.services.reminder_service import reminder_service

TRACKING_STORE_FILE = Path(__file__).resolve().parent.parent.parent / "uploads" / "tracking_store.json"


class ChecklistOrderError(ValueError):
    """Raised when a user tries to complete or undo checklist steps out of guided order."""
    pass


BANK_FRAUD_DIRECTORY: Dict[str, Dict[str, str]] = {
    "sbi": {
        "name": "State Bank of India (SBI)",
        "email": "customercare@sbi.co.in",
        "helpline": "1800111109 / 18001234",
        "portal": "https://sbi.co.in/web/customer-care/cyber-security",
    },
    "hdfc": {
        "name": "HDFC Bank",
        "email": "report.fraud@hdfcbank.com",
        "helpline": "18002026161 / 18602676161",
        "portal": "https://www.hdfcbank.com/personal/useful-links/security",
    },
    "icici": {
        "name": "ICICI Bank",
        "email": "antiphishing@icicibank.com",
        "helpline": "18002662 / 18001080",
        "portal": "https://www.icicibank.com/cyber-security",
    },
    "axis": {
        "name": "Axis Bank",
        "email": "nodal.officer@axisbank.com",
        "helpline": "18604195555 / 18605005555",
        "portal": "https://www.axisbank.com/support/report-fraud",
    },
    "pnb": {
        "name": "Punjab National Bank (PNB)",
        "email": "care@pnb.co.in",
        "helpline": "18001802222",
        "portal": "https://www.pnbindia.in",
    },
    "kotak": {
        "name": "Kotak Mahindra Bank",
        "email": "nodal.officer@kotak.com",
        "helpline": "18602662666",
        "portal": "https://www.kotak.com/en/customer-service/grievance-redressal.html",
    },
    "yes": {
        "name": "YES BANK",
        "email": "yestouch@yesbank.in",
        "helpline": "18001200",
        "portal": "https://www.yesbank.in/security-at-yes-bank",
    },
    "canara": {
        "name": "Canara Bank",
        "email": "hodcs@canarabank.com",
        "helpline": "18001030",
        "portal": "https://canarabank.com",
    },
    "bob": {
        "name": "Bank of Baroda",
        "email": "gm.ops.ho@bankofbaroda.com",
        "helpline": "18005700",
        "portal": "https://www.bankofbaroda.in",
    },
    "union": {
        "name": "Union Bank of India",
        "email": "customercare@unionbankofindia.bank.in",
        "helpline": "1800222244",
        "portal": "https://www.unionbankofindia.co.in",
    },
    "paytm": {
        "name": "Paytm Payments Bank",
        "email": "cybercell@paytmbank.com",
        "helpline": "01204456456",
        "portal": "https://www.paytmbank.com",
    },
}


def resolve_bank_contact(bank_name: Optional[str]) -> Dict[str, str]:
    """Resolves official fraud desk email and helpline from bank name."""
    if not bank_name:
        return BANK_FRAUD_DIRECTORY["sbi"]
    low = bank_name.lower()
    if "hdfc" in low:
        return BANK_FRAUD_DIRECTORY["hdfc"]
    if "icici" in low:
        return BANK_FRAUD_DIRECTORY["icici"]
    if "axis" in low:
        return BANK_FRAUD_DIRECTORY["axis"]
    if "pnb" in low or "punjab national" in low:
        return BANK_FRAUD_DIRECTORY["pnb"]
    if "kotak" in low:
        return BANK_FRAUD_DIRECTORY["kotak"]
    if "yes" in low:
        return BANK_FRAUD_DIRECTORY["yes"]
    if "canara" in low:
        return BANK_FRAUD_DIRECTORY["canara"]
    if "baroda" in low or "bob" in low:
        return BANK_FRAUD_DIRECTORY["bob"]
    if "union" in low:
        return BANK_FRAUD_DIRECTORY["union"]
    if "paytm" in low:
        return BANK_FRAUD_DIRECTORY["paytm"]
    if "sbi" in low or "state bank" in low:
        return BANK_FRAUD_DIRECTORY["sbi"]
    return {
        "name": bank_name,
        "email": "customercare@sbi.co.in",
        "helpline": "1930 / Bank Toll-Free",
        "portal": "https://cybercrime.gov.in/",
    }


CORE_ACTION_KEY_BY_ID: Dict[str, str] = {
    "chk_10m_1930": "CALL_1930",
    "chk_10m_bank": "INFORM_BANK",
    "chk_10m_evidence": "PRESERVE_EVIDENCE",
    "chk_10m_instructions": "FOLLOW_INSTRUCTIONS",
    "chk_1h_process": "PREPARE_REPORT_DATA",
    "chk_1h_portal": "FILE_PORTAL",
    "chk_1h_share_bank": "SEND_BANK_EMAIL",
    "chk_1h_save_ref": "SAVE_REFERENCES",
    "chk_24h_bank_followup": "BANK_FOLLOWUP",
    "chk_24h_ack_details": "ARCHIVE_ACKNOWLEDGEMENTS",
    "chk_24h_status_check": "CHECK_STATUS",
    "chk_24h_preserve_extra": "PRESERVE_EXTRA_EVIDENCE",
}




DEFAULT_OFFICIAL_LINKS = [
    OfficialLinkItem(
        name="National Cybercrime Reporting Portal (NCRP)",
        url="https://cybercrime.gov.in/",
        category="GOVERNMENT_PORTAL",
        description="Official Government of India citizen portal (Ministry of Home Affairs) for lodging financial cyber fraud complaints.",
        verified=True,
        badge_text="Official GOV.IN Portal"
    ),
    OfficialLinkItem(
        name="Citizen Financial Cyber Fraud Helpline (1930)",
        url="tel:1930",
        category="NATIONAL_HELPLINE",
        description="Direct national toll-free helpline connecting victims with RBI, banks, and payment intermediaries in real-time.",
        verified=True,
        helpline_number="1930",
        badge_text="24x7 Toll-Free Helpline"
    ),
    OfficialLinkItem(
        name="State Bank of India (SBI) Cyber Fraud Desk",
        url="https://sbi.co.in/web/customer-care/cyber-security",
        category="BANK_PORTAL",
        description="Official SBI cyber security & unauthorized transaction dispute portal.",
        verified=True,
        helpline_number="1800111109 / 18001234",
        badge_text="SBI Nodal Helpdesk"
    ),
    OfficialLinkItem(
        name="HDFC Bank Cyber Security & Fraud Reporting",
        url="https://www.hdfcbank.com/personal/useful-links/security",
        category="BANK_PORTAL",
        description="HDFC 24x7 emergency card and netbanking dispute registration portal.",
        verified=True,
        helpline_number="18002026161",
        badge_text="HDFC Emergency Desk"
    ),
    OfficialLinkItem(
        name="ICICI Bank Anti-Phishing & Fraud Cell",
        url="https://www.icicibank.com/cyber-security",
        category="BANK_PORTAL",
        description="Official ICICI security portal for reporting fraudulent UPI transactions and unauthorized debits.",
        verified=True,
        helpline_number="18002662 / 18001080",
        badge_text="ICICI Fraud Cell"
    ),
    OfficialLinkItem(
        name="Axis Bank Fraud Dispute Center",
        url="https://www.axisbank.com/support/report-fraud",
        category="BANK_PORTAL",
        description="Axis Bank emergency dispute logging and debit freeze service.",
        verified=True,
        helpline_number="18604195555",
        badge_text="Axis Nodal Center"
    ),
    OfficialLinkItem(
        name="Punjab National Bank (PNB) Cyber Care",
        url="https://www.pnbindia.in",
        category="BANK_PORTAL",
        description="PNB customer care and emergency debit hotlisting desk.",
        verified=True,
        helpline_number="18001802222",
        badge_text="PNB Cyber Care"
    )
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.astimezone(timezone.utc)
    return dt.astimezone(timezone.utc)


def create_default_checklist(case_id: str, start_time: Optional[datetime] = None) -> List[EmergencyChecklistItem]:
    """Generates the official 3-stage guided emergency checklist in strict execution order."""
    base_start = _ensure_utc(start_time) or _utcnow()
    sla_mins = settings.STEP_REMINDER_MINUTES
    return [
        # STAGE 1: WITHIN 10 MINUTES
        EmergencyChecklistItem(
            id="chk_10m_1930",
            step_order=1,
            core_action_key="CALL_1930",
            stage=ActionStage.WITHIN_10_MINUTES,
            title="Contact the national cybercrime helpline at 1930.",
            description="Immediately call 1930 to initiate the Citizen Financial Cyber Fraud Reporting System (CFCFRS) alert across banking channels.",
            is_completed=False,
            started_at=base_start,
            due_at=base_start + timedelta(minutes=sla_mins),
            is_locked=False,
            is_auto_completable=False,
            action_url="tel:1930",
            action_label="Call 1930 Helpline",
            category="NATIONAL_HELPLINE"
        ),
        EmergencyChecklistItem(
            id="chk_10m_bank",
            step_order=2,
            core_action_key="INFORM_BANK",
            stage=ActionStage.WITHIN_10_MINUTES,
            title="Inform the bank through its official channels.",
            description="Call your bank's toll-free fraud helpline or draft & send the GoldenHour Bank Fraud Alert Email to request an immediate stop-payment or lien flag.",
            is_completed=False,
            is_locked=True,
            is_auto_completable=False,
            action_url="#bank-email-draft",
            action_label="Draft Bank Alert Email",
            category="BANK_ALERT"
        ),
        EmergencyChecklistItem(
            id="chk_10m_evidence",
            step_order=3,
            core_action_key="PRESERVE_EVIDENCE",
            stage=ActionStage.WITHIN_10_MINUTES,
            title="Preserve transaction receipts and communication evidence.",
            description="Upload high-resolution screenshots of the debit notification, UPI app screen showing 12-digit UTR, SMS alerts, and chat logs to your vault.",
            is_completed=False,
            is_locked=True,
            is_auto_completable=True,
            action_url="/dashboard/report",
            action_label="Open Evidence Vault",
            category="EVIDENCE_PRESERVATION"
        ),
        EmergencyChecklistItem(
            id="chk_10m_instructions",
            step_order=4,
            core_action_key="FOLLOW_INSTRUCTIONS",
            stage=ActionStage.WITHIN_10_MINUTES,
            title="Follow official instructions.",
            description="Follow guidance from the 1930 operator or your bank branch nodal manager; never share UPI PIN, OTP, or passwords with anyone.",
            is_completed=False,
            is_locked=True,
            is_auto_completable=False,
            action_url="/dashboard/assistant",
            action_label="AI Emergency Guide",
            category="COMPLIANCE"
        ),

        # STAGE 2: WITHIN 1 HOUR
        EmergencyChecklistItem(
            id="chk_1h_process",
            step_order=5,
            core_action_key="PREPARE_REPORT_DATA",
            stage=ActionStage.WITHIN_1_HOUR,
            title="Complete the financial cybercrime reporting process.",
            description="Verify extracted transaction details (12-digit UTR, debit timestamp, sender account, scammer VPA) for formal submission.",
            is_completed=False,
            is_locked=True,
            is_auto_completable=False,
            action_url=f"/dashboard/cases/{case_id}/verification",
            action_label="Verify UTR Parameters",
            category="FINANCIAL_REPORTING"
        ),
        EmergencyChecklistItem(
            id="chk_1h_portal",
            step_order=6,
            core_action_key="FILE_PORTAL",
            stage=ActionStage.WITHIN_1_HOUR,
            title="Submit a complaint through the official cybercrime portal.",
            description="Open cybercrime.gov.in to formally log the cyber incident using your GoldenHour generated Cybercrime Dossier.",
            is_completed=False,
            is_locked=True,
            is_auto_completable=True,
            action_url="https://cybercrime.gov.in/",
            action_label="Open cybercrime.gov.in",
            category="OFFICIAL_PORTAL"
        ),
        EmergencyChecklistItem(
            id="chk_1h_share_bank",
            step_order=7,
            core_action_key="SEND_BANK_EMAIL",
            stage=ActionStage.WITHIN_1_HOUR,
            title="Share evidence with the bank.",
            description="Send the drafted Bank Fraud Alert Email with transaction details & PDF attachments to your bank nodal fraud desk.",
            is_completed=False,
            is_locked=True,
            is_auto_completable=True,
            action_url="#bank-email-draft",
            action_label="Send Bank Email Draft",
            category="BANK_COMMUNICATION"
        ),
        EmergencyChecklistItem(
            id="chk_1h_save_ref",
            step_order=8,
            core_action_key="SAVE_REFERENCES",
            stage=ActionStage.WITHIN_1_HOUR,
            title="Save acknowledgement and reference numbers.",
            description="Record your 1930 NCRP Acknowledgement Token and Bank Dispute Service Request (SR) number in the Case Tracker.",
            is_completed=False,
            is_locked=True,
            is_auto_completable=True,
            action_url="#ref-numbers-card",
            action_label="Add Reference Numbers",
            category="RECORD_KEEPING"
        ),

        # STAGE 3: WITHIN 24 HOURS
        EmergencyChecklistItem(
            id="chk_24h_bank_followup",
            step_order=9,
            core_action_key="BANK_FOLLOWUP",
            stage=ActionStage.WITHIN_24_HOURS,
            title="Follow up with the bank.",
            description="Contact your home branch or nodal officer with your dispute SR number to verify if an inter-bank lien requisition was served.",
            is_completed=False,
            is_locked=True,
            is_auto_completable=False,
            action_url="/dashboard/emergency",
            action_label="Bank Contacts Directory",
            category="BANK_FOLLOWUP"
        ),
        EmergencyChecklistItem(
            id="chk_24h_ack_details",
            step_order=10,
            core_action_key="ARCHIVE_ACKNOWLEDGEMENTS",
            stage=ActionStage.WITHIN_24_HOURS,
            title="Keep complaint acknowledgement details safely.",
            description="Preserve digital and printed copies of all acknowledgement receipts, reference tokens, and email delivery timestamps.",
            is_completed=False,
            is_locked=True,
            is_auto_completable=True,
            action_url=f"/dashboard/cases/{case_id}/complaints",
            action_label="Export All Documents",
            category="DOCUMENT_ARCHIVE"
        ),
        EmergencyChecklistItem(
            id="chk_24h_status_check",
            step_order=11,
            core_action_key="CHECK_STATUS",
            stage=ActionStage.WITHIN_24_HOURS,
            title="Check complaint status through official channels.",
            description="Visit cybercrime.gov.in -> 'Check Status' using your NCRP token. Never entertain third-party callers claiming fund recovery.",
            is_completed=False,
            is_locked=True,
            is_auto_completable=False,
            action_url="https://cybercrime.gov.in/",
            action_label="Check Portal Status",
            category="STATUS_TRACKING"
        ),
        EmergencyChecklistItem(
            id="chk_24h_preserve_extra",
            step_order=12,
            core_action_key="PRESERVE_EXTRA_EVIDENCE",
            stage=ActionStage.WITHIN_24_HOURS,
            title="Preserve all additional evidence.",
            description="Archive your updated bank account statement showing the debit entry, call recording files, and SMS audit trails.",
            is_completed=False,
            is_locked=True,
            is_auto_completable=True,
            action_url="/dashboard/report",
            action_label="Upload Additional Vault Files",
            category="EVIDENCE_PRESERVATION"
        )
    ]



class CaseTrackingService:
    def __init__(self):
        self._tracking_store: Dict[str, CaseTrackingDetail] = {}
        self._seed_demo_tracking()
        self._load_from_disk()

    def _save_to_disk(self):
        try:
            TRACKING_STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
            data = {}
            for cid, detail in self._tracking_store.items():
                data[cid] = detail.dict() if hasattr(detail, "dict") else detail.model_dump()
            with open(TRACKING_STORE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, default=str, indent=2)
        except Exception as e:
            print(f"[CaseTrackingService] Could not persist tracking: {e}")

    def _load_from_disk(self):
        try:
            if TRACKING_STORE_FILE.exists():
                with open(TRACKING_STORE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for cid, detail_data in data.items():
                    try:
                        for dt_field in [
                            "created_at",
                            "updated_at",
                            "submission_confirmed_at",
                            "complaint_status_updated_at",
                            "bank_email_sent_at",
                        ]:
                            if isinstance(detail_data.get(dt_field), str):
                                detail_data[dt_field] = _ensure_utc(
                                    datetime.fromisoformat(detail_data[dt_field].replace("Z", "+00:00"))
                                )
                        for idx, item in enumerate(detail_data.get("checklist_items", [])):
                            for idt in ("completed_at", "started_at", "due_at", "reminder_sent_at"):
                                if isinstance(item.get(idt), str):
                                    item[idt] = _ensure_utc(
                                        datetime.fromisoformat(item[idt].replace("Z", "+00:00"))
                                    )
                            if not item.get("step_order"):
                                item["step_order"] = idx + 1
                            if not item.get("core_action_key"):
                                item["core_action_key"] = CORE_ACTION_KEY_BY_ID.get(item.get("id", ""))
                            if item.get("id") == "chk_10m_bank" and item.get("title") == "Inform the bank through official channels.":
                                item["title"] = "Inform the bank through its official channels."
                                item["action_url"] = "#bank-email-draft"
                                item["action_label"] = "Draft Bank Alert Email"
                            elif item.get("id") == "chk_1h_save_ref" and item.get("title") == "Save complaint acknowledgement details.":
                                item["title"] = "Save acknowledgement and reference numbers."
                            elif item.get("id") == "chk_24h_status_check" and item.get("title") == "Check complaint status.":
                                item["title"] = "Check complaint status through official channels."
                            elif item.get("id") == "chk_24h_ack_details" and item.get("title") == "Keep acknowledgement details safely.":
                                item["title"] = "Keep complaint acknowledgement details safely."
                            elif item.get("id") == "chk_24h_preserve_extra" and item.get("title") == "Preserve additional evidence.":
                                item["title"] = "Preserve all additional evidence."
                        for event in detail_data.get("timeline", []):
                            if isinstance(event.get("timestamp"), str):
                                event["timestamp"] = _ensure_utc(
                                    datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
                                )
                        for note in detail_data.get("follow_up_notes", []):
                            if isinstance(note.get("created_at"), str):
                                note["created_at"] = _ensure_utc(
                                    datetime.fromisoformat(note["created_at"].replace("Z", "+00:00"))
                                )
                            if isinstance(note.get("updated_at"), str):
                                note["updated_at"] = _ensure_utc(
                                    datetime.fromisoformat(note["updated_at"].replace("Z", "+00:00"))
                                )
                        for hist in detail_data.get("status_history", []):
                            if isinstance(hist.get("updated_at"), str):
                                hist["updated_at"] = _ensure_utc(
                                    datetime.fromisoformat(hist["updated_at"].replace("Z", "+00:00"))
                                )
                        detail = CaseTrackingDetail(**detail_data)
                        self._sync_step_states(detail, evaluate_reminders=False)
                        self._tracking_store[cid] = detail
                    except Exception as item_exc:
                        print(f"[CaseTrackingService] Skipping corrupted tracking entry '{cid}': {item_exc}")
        except Exception as e:
            print(f"[CaseTrackingService] Could not load tracking store: {e}")


    def _seed_demo_tracking(self):
        """Pre-populates realistic tracking history for demo cases."""
        now = _utcnow()

        # Seed Tracking for Demo Case 101 (Active Golden Hour incident)
        chk_101 = create_default_checklist("case_101", start_time=now - timedelta(minutes=45))
        chk_101[0].is_completed = True
        chk_101[0].started_at = now - timedelta(minutes=45)
        chk_101[0].completed_at = now - timedelta(minutes=35)
        chk_101[0].elapsed_seconds = 600
        chk_101[1].is_completed = True
        chk_101[1].started_at = now - timedelta(minutes=35)
        chk_101[1].completed_at = now - timedelta(minutes=25)
        chk_101[1].elapsed_seconds = 600
        chk_101[2].is_completed = True
        chk_101[2].started_at = now - timedelta(minutes=25)
        chk_101[2].completed_at = now - timedelta(minutes=20)
        chk_101[2].elapsed_seconds = 300
        chk_101[3].started_at = now - timedelta(minutes=20)
        chk_101[3].due_at = (now - timedelta(minutes=20)) + timedelta(minutes=settings.STEP_REMINDER_MINUTES)
        chk_101[3].is_locked = False

        timeline_101 = [
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Fraud Incident Reported by Citizen",
                description="Case GH-2024-8912 initialized. Amount: ₹24,500 lost via fake electricity bill payment link.",
                event_type="CASE_INITIALIZED",
                timestamp=now - timedelta(minutes=45),
                badge_variant="crimson"
            ),
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Evidence Uploaded to Private Vault",
                description="2 files uploaded: 'phonepe_payment_receipt_24500.png' and 'electricity_threat_sms.png'.",
                event_type="EVIDENCE_UPLOADED",
                timestamp=now - timedelta(minutes=40),
                badge_variant="gold"
            ),
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="AI OCR & Entity Extraction Complete (Module 3)",
                description="Claude Vision & PaddleOCR extracted 12-digit UTR 412890563412 with 98% confidence. Scammer VPA: rewards.claim77@ybl.",
                event_type="AI_EXTRACTION",
                timestamp=now - timedelta(minutes=37),
                badge_variant="default"
            ),
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Citizen Verification Sealed (Module 4)",
                description="Complainant inspected parameters, confirmed transaction details, and sealed verification status.",
                event_type="USER_VERIFIED",
                timestamp=now - timedelta(minutes=35),
                badge_variant="emerald"
            ),
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Emergency Helpline 1930 Contacted",
                description="Citizen completed initial telephone call to National Cyber Helpline (1930). Operator logged incident.",
                event_type="HELPLINE_CONTACTED",
                timestamp=now - timedelta(minutes=30),
                badge_variant="emerald"
            ),
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Bank Fraud Hotspot Alert Dispatched",
                description="Informed issuing bank via official fraud emergency line. Stop-payment flag requested.",
                event_type="BANK_DISPUTE_SUBMITTED",
                timestamp=now - timedelta(minutes=25),
                badge_variant="default"
            ),
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="4 Legal Complaint Documents Generated (Module 6)",
                description="Formal Bank Letter, Freeze Requisition, 1930 Script, and Cybercrime Dossier compiled in English.",
                event_type="COMPLAINTS_GENERATED",
                timestamp=now - timedelta(minutes=20),
                badge_variant="gold"
            )
        ]

        notes_101 = [
            FollowUpNote(
                id=str(uuid.uuid4()),
                note_text="Called 1930 operator at 12:15 PM. They assigned an initial intake token and advised uploading transaction receipt on cybercrime.gov.in.",
                author="Citizen Complainant",
                category="1930 Helpline Call",
                created_at=now - timedelta(minutes=28)
            ),
            FollowUpNote(
                id=str(uuid.uuid4()),
                note_text="Called SBI Customer Care. Executive gave Service Request SR-88192031 and advised submitting written dispute letter at branch.",
                author="Citizen Complainant",
                category="Bank Support Call",
                created_at=now - timedelta(minutes=22)
            )
        ]

        self._tracking_store["case_101"] = CaseTrackingDetail(
            case_id="case_101",
            case_number="GH-2024-8912",
            victim_id="user_demo_772",
            title="Unauthorized PhonePe Transfer via Fake Electricity Bill Link",
            amount_lost=24500.0,
            transaction_id_utr="412890563412",
            beneficiary_upi_id="rewards.claim77@ybl",
            beneficiary_bank="YES BANK",
            current_status=TrackingStatus.REPORTED_TO_1930,
            created_at=now - timedelta(minutes=45),
            updated_at=now - timedelta(minutes=10),
            golden_hour_active=True,
            ncrp_acknowledgement_token="2024/NCRP/819203",
            ncrp_submission_confirmed=True,
            bank_dispute_sr_number="SBI-SR-88192031",
            bank_submission_confirmed=True,
            police_station_ref=None,
            submission_confirmed_at=now - timedelta(minutes=20),
            checklist_items=chk_101,
            timeline=timeline_101,
            follow_up_notes=notes_101,
            ready_documents=self._build_ready_docs("case_101", "GH-2024-8912"),
            follow_up_info=self._build_follow_up_info("State Bank of India (SBI)"),
            important_next_actions=[
                "Submit formal cyber complaint at https://cybercrime.gov.in/ using your generated Dossier.",
                "Email generated Bank Freeze / Lien Requisition to customercare@sbi.co.in with UTR 412890563412.",
                "Save your NCRP acknowledgement receipt PDF and keep reference number handy for bank branch visit."
            ]
        )

        # Seed Tracking for Demo Case 102
        chk_102 = create_default_checklist("case_102")
        for i in range(6):
            chk_102[i].is_completed = True
            chk_102[i].completed_at = now - timedelta(days=1, hours=i)

        timeline_102 = [
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Case Initialized: OLX Advance Shipping Fee Scam",
                description="Case GH-2024-7621 registered for ₹15,000 lost via fake QR code.",
                event_type="CASE_INITIALIZED",
                timestamp=now - timedelta(days=2),
                badge_variant="crimson"
            ),
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Evidence Uploaded",
                description="Screenshot of WhatsApp QR code discussion uploaded.",
                event_type="EVIDENCE_UPLOADED",
                timestamp=now - timedelta(days=2),
                badge_variant="gold"
            ),
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Official 1930 Token Recorded",
                description="Citizen confirmed 1930 registration with token NCRP-2024-991823.",
                event_type="REFERENCE_LOGGED",
                timestamp=now - timedelta(days=1, hours=18),
                badge_variant="emerald"
            ),
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Lien Inquiry Active with Beneficiary Bank",
                description="Bank nodal officer acknowledged dispute SR-AXIS-449102. Lien status inquiry forwarded to Axis Bank.",
                event_type="STATUS_UPDATED",
                timestamp=now - timedelta(days=1, hours=6),
                badge_variant="gold"
            )
        ]

        self._tracking_store["case_102"] = CaseTrackingDetail(
            case_id="case_102",
            case_number="GH-2024-7621",
            victim_id="user_demo_772",
            title="OLX Advance Shipping Fee Scam via Fake QR Code",
            amount_lost=15000.0,
            transaction_id_utr="412988129034",
            beneficiary_upi_id="merchantpay.secure@okaxis",
            beneficiary_bank="Axis Bank",
            current_status=TrackingStatus.LIEN_INQUIRY_ACTIVE,
            created_at=now - timedelta(days=2),
            updated_at=now - timedelta(days=1),
            golden_hour_active=False,
            ncrp_acknowledgement_token="2024/NCRP/991823",
            ncrp_submission_confirmed=True,
            bank_dispute_sr_number="AXIS-SR-449102",
            bank_submission_confirmed=True,
            police_station_ref=None,
            submission_confirmed_at=now - timedelta(days=1, hours=18),
            checklist_items=chk_102,
            timeline=timeline_102,
            follow_up_notes=[
                FollowUpNote(
                    id=str(uuid.uuid4()),
                    note_text="Branch visit completed. Handed over physical printout of Freeze Request to Chief Manager. Manager confirmed lien inquiry logged.",
                    author="Citizen Complainant",
                    category="Branch Visit",
                    created_at=now - timedelta(days=1, hours=10)
                )
            ],
            ready_documents=self._build_ready_docs("case_102", "GH-2024-7621"),
            follow_up_info=self._build_follow_up_info("Axis Bank"),
            important_next_actions=[
                "Check NCRP portal for status updates from cybercrime cell.",
                "Follow up with Axis Bank Nodal Officer regarding lien inquiry response."
            ]
        )

    def _build_ready_docs(self, case_id: str, case_number: str) -> List[ReadyDocumentItem]:
        """Constructs ready download links for all 5 R1 complaint pack documents."""
        from app.services.complaint_service import complaint_service
        bundle = complaint_service.get_existing_bundle(case_id)
        case = dashboard_service._cases.get(case_id)
        fallback_gen_at = None
        if case and getattr(case, "complaint_pack_generated_at", None):
            try:
                fallback_gen_at = datetime.fromisoformat(case.complaint_pack_generated_at)
            except Exception:
                fallback_gen_at = None

        specs = [
            (
                "HELPLINE_1930_SCRIPT",
                "1930 Helpline Call Script",
                "Structured verbal script with UTR, amount, date/time, payee UPI ID, and incident summary for rapid 1930 reporting.",
                "WITHIN_10_MINUTES",
            ),
            (
                "CYBERCRIME_PORTAL_DRAFT",
                "Cybercrime Portal Complaint Draft",
                "Structured complaint dossier organized for copy-paste filing on the official National Cybercrime Reporting Portal (cybercrime.gov.in).",
                "WITHIN_1_HOUR",
            ),
            (
                "BANK_FRAUD_COMPLAINT",
                "Bank Fraud Complaint Letter",
                "Formal dispute letter invoking RBI Customer Protection Circular for prompt reporting of unauthorized UPI debits.",
                "WITHIN_10_MINUTES",
            ),
            (
                "BANK_FREEZE_REQUEST",
                "Bank Account Freeze Request Draft",
                "Urgent requisition requesting the bank to investigate and take appropriate lien/hold action on the suspected beneficiary account.",
                "WITHIN_1_HOUR",
            ),
            (
                "SUPPORTING_EVIDENCE_SUMMARY",
                "Supporting Evidence Summary",
                "Complete index of uploaded screenshot references, extracted transaction parameters, evidence descriptions, and incident summary.",
                "WITHIN_1_HOUR",
            ),
        ]

        items: List[ReadyDocumentItem] = []
        for doc_type, default_title, desc, stage in specs:
            doc_obj = bundle.documents.get(doc_type) if bundle and bundle.documents else None
            gen_at = doc_obj.generated_at if doc_obj else (bundle.created_at if bundle else fallback_gen_at)
            if doc_obj:
                doc_status = "User Edited" if doc_obj.is_user_edited else "Ready"
                title = doc_obj.title
            elif gen_at:
                doc_status = "Ready"
                title = default_title
            else:
                doc_status = "Ready (Auto-Generates on Open)"
                title = default_title

            items.append(
                ReadyDocumentItem(
                    doc_type=doc_type,
                    title=title,
                    description=desc,
                    pdf_url=f"/api/v1/complaints/cases/{case_id}/{doc_type}/pdf",
                    view_url=f"/dashboard/cases/{case_id}/complaints",
                    is_ready=True,
                    recommended_stage=stage,
                    status=doc_status,
                    generated_at=gen_at,
                )
            )
        return items

    def _build_follow_up_info(self, bank_name: str = "State Bank of India") -> FollowUpInfo:
        return FollowUpInfo(
            primary_bank_name=bank_name,
            primary_bank_helpline="1800111109 / 18001234",
            bank_fraud_email="customercare@sbi.co.in",
            cybercrime_helpline="1930",
            cybercrime_portal_url="https://cybercrime.gov.in/",
            next_follow_up_target="Within 24 Hours of reporting",
            recommended_action="Email freeze requisition to nodal desk and monitor 1930 portal ticket status.",
            bank_nodal_advisory=(
                "Under RBI circular DBR.No.Leg.BC.78/09.07.005/2017-18, immediate notification within 3 working days "
                "limits customer liability for unauthorized third-party electronic transactions. Always obtain and preserve "
                "a formal dispute acknowledgment token."
            )
        )

    def _get_or_create_tracking(self, case_id: str, victim_id: str) -> CaseTrackingDetail:
        """Retrieves tracking detail or initializes a fresh record for any case owned by victim_id."""
        if case_id in self._tracking_store:
            existing = self._tracking_store[case_id]
            if existing.victim_id == victim_id:
                return existing

        # Retrieve underlying case details scoped strictly to victim_id
        case = dashboard_service.get_case_detail(case_id, victim_id)
        if not case:
            raise ValueError(f"Case '{case_id}' not found or access denied.")

        case_number = case.case_number
        title = case.title
        amount = case.amount_lost
        utr = case.transaction_id_utr
        vpa = case.beneficiary_upi_id
        bank = case.beneficiary_bank or "Primary Bank"
        created_at = _ensure_utc(case.created_at) or _utcnow()
        golden_hour = case.golden_hour_active

        chk = create_default_checklist(case_id, start_time=created_at)
        now = _utcnow()

        timeline = [
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Case Initialized in GoldenHour",
                description=f"Incident registered. Guided 30-minute SLA started for Step 1 of case {case_number}.",
                event_type="CASE_INITIALIZED",
                timestamp=created_at,
                badge_variant="crimson"
            )
        ]

        if case and case.evidence_items:
            timeline.append(TimelineEvent(
                id=str(uuid.uuid4()),
                title="Evidence Preserved in Private Vault",
                description=f"{len(case.evidence_items)} file(s) attached to case and ready for Step 3 verification.",
                event_type="EVIDENCE_UPLOADED",
                timestamp=now - timedelta(minutes=1),
                badge_variant="gold"
            ))

        new_tracking = CaseTrackingDetail(
            case_id=case_id,
            case_number=case_number,
            victim_id=victim_id,
            title=title,
            amount_lost=amount,
            transaction_id_utr=utr,
            beneficiary_upi_id=vpa,
            beneficiary_bank=bank,
            current_status=TrackingStatus.CASE_INITIALIZED,
            created_at=created_at,
            updated_at=now,
            golden_hour_active=golden_hour,
            incident_timestamp_utc=getattr(case, "incident_timestamp_utc", None) if case else None,
            incident_timestamp_confirmed=getattr(case, "incident_timestamp_confirmed", False) if case else False,
            transaction_date=getattr(case, "transaction_date", None) if case else None,
            transaction_time=getattr(case, "transaction_time", None) if case else None,
            complaint_pack_generation_ms=getattr(case, "complaint_pack_generation_ms", None) if case else None,
            complaint_pack_generated_at=getattr(case, "complaint_pack_generated_at", None) if case else None,
            checklist_items=chk,
            timeline=timeline,
            follow_up_notes=[],
            ready_documents=self._build_ready_docs(case_id, case_number),
            follow_up_info=self._build_follow_up_info(bank or "Issuing Bank"),
            important_next_actions=[
                "Dial 1930 Cybercrime Helpline immediately.",
                "Inform bank to log an unauthorized debit dispute.",
                "Download and email the AI-generated Freeze Requisition to your bank."
            ]
        )

        self._tracking_store[case_id] = new_tracking
        self._save_to_disk()
        return new_tracking

    def sync_case_metadata(self, case_id: str, case_obj: Any = None):
        """Syncs confirmed case metadata & UTC timestamp into the tracking record."""
        if case_id not in self._tracking_store:
            return
        case = case_obj or dashboard_service._cases.get(case_id)
        if not case:
            return
        tracking = self._tracking_store[case_id]
        tracking.amount_lost = case.amount_lost
        tracking.transaction_id_utr = case.transaction_id_utr
        tracking.beneficiary_upi_id = case.beneficiary_upi_id
        tracking.beneficiary_bank = case.beneficiary_bank
        tracking.golden_hour_active = case.golden_hour_active
        tracking.incident_timestamp_utc = getattr(case, "incident_timestamp_utc", None)
        tracking.incident_timestamp_confirmed = getattr(case, "incident_timestamp_confirmed", False)
        tracking.transaction_date = getattr(case, "transaction_date", None)
        tracking.transaction_time = getattr(case, "transaction_time", None)
        tracking.complaint_pack_generation_ms = getattr(case, "complaint_pack_generation_ms", None)
        tracking.complaint_pack_generated_at = getattr(case, "complaint_pack_generated_at", None)
        self._save_to_disk()

    def _resolve_victim_profile(self, tracking: CaseTrackingDetail, current_user: Optional[UserProfile] = None) -> Dict[str, str]:
        """Resolves victim details dynamically without leaking hardcoded mock names."""
        case = dashboard_service._cases.get(tracking.case_id)
        profile = current_user
        if not profile and case and case.contact_email:
            profile = auth_service.get_user_by_email(case.contact_email)
        if not profile:
            profile = auth_service.get_user_by_id(tracking.victim_id)
        if not profile:
            profile = auth_service.get_primary_user()

        name = (profile.full_name if profile and profile.full_name else None) or "Citizen Complainant"
        phone = (
            (case.contact_phone if case and case.contact_phone else None)
            or (profile.phone_number if profile and profile.phone_number else None)
            or "+91-XXXXXXXXXX"
        )
        email = (
            (case.contact_email if case and case.contact_email else None)
            or (profile.email if profile and profile.email else None)
            or "citizen@goldenhour.in"
        )
        bank = (
            (profile.bank_name if profile and profile.bank_name else None)
            or (tracking.follow_up_info.primary_bank_name if tracking.follow_up_info else None)
            or "State Bank of India (SBI)"
        )
        return {"name": name, "phone": phone, "email": email, "bank": bank}

    def _sync_step_states(
        self,
        tracking: CaseTrackingDetail,
        current_user: Optional[UserProfile] = None,
        evaluate_reminders: bool = True,
    ) -> None:
        """
        Keeps step ordering, lock flags, 30-min SLA deadlines, and overdue reminders
        consistent with actual timestamps.
        """
        now = _utcnow()
        sla_mins = settings.STEP_REMINDER_MINUTES
        ordered = sorted(tracking.checklist_items, key=lambda x: x.step_order)

        active_item: Optional[EmergencyChecklistItem] = None
        last_completed_at: datetime = _ensure_utc(tracking.created_at) or now

        for idx, item in enumerate(ordered):
            if not item.step_order:
                item.step_order = idx + 1
            if not item.core_action_key:
                item.core_action_key = CORE_ACTION_KEY_BY_ID.get(item.id)

            item.started_at = _ensure_utc(item.started_at)
            item.due_at = _ensure_utc(item.due_at)
            item.completed_at = _ensure_utc(item.completed_at)
            item.reminder_sent_at = _ensure_utc(item.reminder_sent_at)

            if item.is_completed:
                item.is_locked = False
                item.is_overdue = False
                if item.completed_at and item.started_at and item.elapsed_seconds is None:
                    item.elapsed_seconds = max(0, int((item.completed_at - item.started_at).total_seconds()))
                if item.completed_at:
                    last_completed_at = item.completed_at
            else:
                if active_item is None:
                    active_item = item
                    item.is_locked = False
                    if item.started_at is None:
                        item.started_at = last_completed_at or now
                    if item.due_at is None:
                        item.due_at = item.started_at + timedelta(minutes=sla_mins)
                    item.is_overdue = now >= item.due_at
                else:
                    item.is_locked = True
                    item.is_overdue = False

        if evaluate_reminders:
            victim = self._resolve_victim_profile(tracking, current_user)
            dispatched = reminder_service.evaluate_case_reminders(
                tracking=tracking,
                recipient_email=victim["email"],
                recipient_phone=victim["phone"],
                sla_minutes=sla_mins,
            )
            if dispatched:
                self._save_to_disk()

        if active_item is not None and active_item.due_at is not None:
            diff_seconds = int((active_item.due_at - now).total_seconds())
            is_overdue = diff_seconds <= 0
            minutes_overdue = max(0, (-diff_seconds) // 60) if is_overdue else 0
            tracking.active_step_sla = ActiveStepSlaStatus(
                active_step_id=active_item.id,
                active_step_order=active_item.step_order,
                active_step_title=active_item.title,
                core_action_key=active_item.core_action_key,
                started_at=active_item.started_at,
                due_at=active_item.due_at,
                seconds_remaining=max(0, diff_seconds),
                minutes_overdue=minutes_overdue,
                is_overdue=is_overdue,
                sla_minutes=sla_mins,
                all_completed=False,
            )
        else:
            tracking.active_step_sla = ActiveStepSlaStatus(
                sla_minutes=sla_mins,
                all_completed=True,
            )

        tracking.reminders = reminder_service.get_case_reminders(tracking.case_id)

    def get_case_tracking(
        self,
        case_id: str,
        victim_id: str,
        current_user: Optional[UserProfile] = None,
    ) -> CaseTrackingDetail:
        tracking = self._get_or_create_tracking(case_id, victim_id)
        # Sync latest case metadata (UTC timestamp, Golden Hour status, confirmed fields)
        case = dashboard_service.get_case_detail(case_id, victim_id)
        if case:
            tracking.amount_lost = case.amount_lost
            tracking.transaction_id_utr = case.transaction_id_utr
            tracking.beneficiary_upi_id = case.beneficiary_upi_id
            tracking.beneficiary_bank = case.beneficiary_bank
            tracking.golden_hour_active = case.golden_hour_active
            tracking.incident_timestamp_utc = getattr(case, "incident_timestamp_utc", None)
            tracking.incident_timestamp_confirmed = getattr(case, "incident_timestamp_confirmed", False)
            tracking.transaction_date = getattr(case, "transaction_date", None)
            tracking.transaction_time = getattr(case, "transaction_time", None)
            tracking.complaint_pack_generation_ms = getattr(case, "complaint_pack_generation_ms", None)
            tracking.complaint_pack_generated_at = getattr(case, "complaint_pack_generated_at", None)
        # Refresh documents, ordered step lock/SLA state, reminders, and next actions
        self._sync_step_states(tracking, current_user=current_user, evaluate_reminders=True)
        tracking.ready_documents = self._build_ready_docs(case_id, tracking.case_number)
        tracking.important_next_actions = self._compute_next_actions(tracking)
        return tracking

    def _compute_next_actions(self, tracking: CaseTrackingDetail) -> List[str]:
        """Computes prioritized next actions based on checklist state."""
        actions: List[str] = []
        pending = [item for item in tracking.checklist_items if not item.is_completed]
        
        if any(item.id == "chk_10m_1930" for item in pending):
            actions.append("URGENT: Dial 1930 Cyber Helpline now to alert the National Cybercrime Network.")
        if any(item.id == "chk_10m_bank" for item in pending):
            actions.append("Call your issuing bank's emergency hotline to place an immediate stop-payment flag.")
        if any(item.id == "chk_1h_portal" for item in pending):
            actions.append("Submit formal complaint on https://cybercrime.gov.in/ using your generated Dossier.")
        if any(item.id == "chk_1h_share_bank" for item in pending):
            actions.append("Email the generated Freeze Requisition Letter to your bank nodal fraud desk.")
        if any(item.id == "chk_1h_save_ref" for item in pending) and not tracking.ncrp_acknowledgement_token:
            actions.append("Manually record your 1930 NCRP Acknowledgement Token in the Reference Numbers card.")
        if any(item.id == "chk_24h_bank_followup" for item in pending):
            actions.append("Follow up with bank branch manager with your dispute Service Request (SR) number.")

        if not actions:
            actions.append("All critical emergency checklist items completed. Monitor official portal status daily.")

        return actions[:4]

    def update_reference_numbers(
        self,
        case_id: str,
        victim_id: str,
        ncrp_token: Optional[str] = None,
        bank_sr_number: Optional[str] = None,
        police_ref: Optional[str] = None,
        confirm_ncrp_submitted: Optional[bool] = None,
        confirm_bank_submitted: Optional[bool] = None
    ) -> CaseTrackingDetail:
        tracking = self.get_case_tracking(case_id, victim_id)
        now = _utcnow()

        updated_items = []
        if ncrp_token is not None and ncrp_token.strip():
            tracking.ncrp_acknowledgement_token = ncrp_token.strip()
            updated_items.append(f"1930/NCRP Token: {ncrp_token.strip()}")
            # Mark checklist item 8 completed
            for it in tracking.checklist_items:
                if it.id == "chk_1h_save_ref":
                    it.is_completed = True
                    it.completed_at = now

        if bank_sr_number is not None and bank_sr_number.strip():
            tracking.bank_dispute_sr_number = bank_sr_number.strip()
            updated_items.append(f"Bank Dispute SR: {bank_sr_number.strip()}")

        if police_ref is not None and police_ref.strip():
            tracking.police_station_ref = police_ref.strip()
            updated_items.append(f"Police/FIR Ref: {police_ref.strip()}")

        if confirm_ncrp_submitted is not None:
            tracking.ncrp_submission_confirmed = confirm_ncrp_submitted
            if confirm_ncrp_submitted:
                for it in tracking.checklist_items:
                    if it.id == "chk_1h_portal":
                        it.is_completed = True
                        it.completed_at = now
                if tracking.current_status == TrackingStatus.CASE_INITIALIZED:
                    tracking.current_status = TrackingStatus.PORTAL_COMPLAINT_FILED

        if confirm_bank_submitted is not None:
            tracking.bank_submission_confirmed = confirm_bank_submitted
            if confirm_bank_submitted:
                for it in tracking.checklist_items:
                    if it.id == "chk_1h_share_bank":
                        it.is_completed = True
                        it.completed_at = now
                if tracking.current_status in [TrackingStatus.CASE_INITIALIZED, TrackingStatus.REPORTED_TO_1930]:
                    tracking.current_status = TrackingStatus.BANK_DISPUTE_SUBMITTED

        if updated_items:
            tracking.submission_confirmed_at = now
            # Automatically tick Stage 2 portal and reference checklist tasks
            for it in tracking.checklist_items:
                if it.id in ["chk_1h_portal", "chk_1h_save_ref"]:
                    it.is_completed = True
                    it.completed_at = now
                    it.completion_source = "AUTOMATIC"

            tracking.timeline.insert(
                0,
                TimelineEvent(
                    id=str(uuid.uuid4()),
                    title="Official Reference Numbers Updated by Citizen",
                    description=f"Citizen logged verified reference details: {', '.join(updated_items)}.",
                    event_type="REFERENCE_LOGGED",
                    timestamp=now,
                    badge_variant="emerald"
                )
            )

        tracking.updated_at = now
        tracking.important_next_actions = self._compute_next_actions(tracking)
        self._save_to_disk()
        return tracking

    def update_tracking_status(
        self,
        case_id: str,
        victim_id: str,
        new_status: TrackingStatus,
        note: Optional[str] = None
    ) -> CaseTrackingDetail:
        tracking = self.get_case_tracking(case_id, victim_id)
        now = _utcnow()

        old_status = tracking.current_status
        tracking.current_status = new_status
        tracking.updated_at = now

        status_text = new_status.value.replace("_", " ").title()
        desc = f"Follow-up status transitioned from {old_status.value} to {new_status.value}."
        if note:
            desc += f" Note: {note}"

        tracking.timeline.insert(
            0,
            TimelineEvent(
                id=str(uuid.uuid4()),
                title=f"Status Updated: {status_text}",
                description=desc,
                event_type="STATUS_UPDATED",
                timestamp=now,
                badge_variant="gold"
            )
        )

        if note:
            tracking.follow_up_notes.insert(
                0,
                FollowUpNote(
                    id=str(uuid.uuid4()),
                    note_text=note,
                    author="Citizen Complainant",
                    category="Status Update Note",
                    created_at=now
                )
            )

        tracking.important_next_actions = self._compute_next_actions(tracking)
        self._save_to_disk()
        return tracking

    def add_follow_up_note(
        self,
        case_id: str,
        victim_id: str,
        note_text: str,
        category: str = "General Follow-up",
        follow_up_date: Optional[str] = None
    ) -> CaseTrackingDetail:
        tracking = self.get_case_tracking(case_id, victim_id)
        now = _utcnow()

        new_note = FollowUpNote(
            id=str(uuid.uuid4()),
            note_text=note_text.strip(),
            author="Citizen Complainant",
            category=category,
            follow_up_date=follow_up_date,
            created_at=now
        )
        tracking.follow_up_notes.insert(0, new_note)
        tracking.updated_at = now

        tracking.timeline.insert(
            0,
            TimelineEvent(
                id=str(uuid.uuid4()),
                title=f"Note Added: {category}",
                description=note_text.strip()[:180] + ("..." if len(note_text) > 180 else ""),
                event_type="NOTE_ADDED",
                timestamp=now,
                badge_variant="default"
            )
        )
        self._save_to_disk()
        return tracking

    def edit_follow_up_note(
        self,
        case_id: str,
        victim_id: str,
        note_id: str,
        new_text: str,
        category: Optional[str] = None,
        follow_up_date: Optional[str] = None
    ) -> CaseTrackingDetail:
        tracking = self.get_case_tracking(case_id, victim_id)
        now = _utcnow()

        target_note = None
        for n in tracking.follow_up_notes:
            if n.id == note_id:
                target_note = n
                n.note_text = new_text.strip()
                if category:
                    n.category = category
                if follow_up_date is not None:
                    n.follow_up_date = follow_up_date
                n.updated_at = now
                break

        if not target_note:
            raise ValueError(f"Follow-up note '{note_id}' not found.")

        tracking.updated_at = now
        tracking.timeline.insert(
            0,
            TimelineEvent(
                id=str(uuid.uuid4()),
                title=f"Note Updated: {target_note.category}",
                description=new_text.strip()[:180] + ("..." if len(new_text) > 180 else ""),
                event_type="NOTE_UPDATED",
                timestamp=now,
                badge_variant="default"
            )
        )
        self._save_to_disk()
        return tracking

    def delete_follow_up_note(
        self,
        case_id: str,
        victim_id: str,
        note_id: str
    ) -> CaseTrackingDetail:
        tracking = self.get_case_tracking(case_id, victim_id)
        now = _utcnow()

        initial_len = len(tracking.follow_up_notes)
        tracking.follow_up_notes = [n for n in tracking.follow_up_notes if n.id != note_id]
        if len(tracking.follow_up_notes) == initial_len:
            raise ValueError(f"Follow-up note '{note_id}' not found.")

        tracking.updated_at = now
        tracking.timeline.insert(
            0,
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Follow-Up Note Removed",
                description="Complainant deleted a saved communication note.",
                event_type="NOTE_DELETED",
                timestamp=now,
                badge_variant="default"
            )
        )
        self._save_to_disk()
        return tracking

    def update_complaint_status(
        self,
        case_id: str,
        victim_id: str,
        status: ComplaintStatus,
        note: Optional[str] = None
    ) -> CaseTrackingDetail:
        """
        Manually updates formal complaint status (ONLY triggered by explicit user action).
        Preserves complete status history trail.
        """
        tracking = self.get_case_tracking(case_id, victim_id)
        now = _utcnow()

        tracking.complaint_status = status
        tracking.complaint_status_updated_at = now
        status_label = status.value.replace("_", " ").title()

        tracking.status_history.insert(
            0,
            StatusHistoryItem(
                id=str(uuid.uuid4()),
                status=status.value,
                status_label=status_label,
                note=note,
                updated_at=now,
                updated_by="Citizen Complainant"
            )
        )

        tracking.updated_at = now
        desc = f"Citizen manually updated complaint status to '{status_label}'."
        if note:
            desc += f" Note: {note}"

        tracking.timeline.insert(
            0,
            TimelineEvent(
                id=str(uuid.uuid4()),
                title=f"Complaint Status: {status_label}",
                description=desc,
                event_type="COMPLAINT_STATUS_CHANGED",
                timestamp=now,
                badge_variant="emerald" if status in [ComplaintStatus.RESOLVED, ComplaintStatus.ACTION_TAKEN] else "gold"
            )
        )

        self._save_to_disk()
        return tracking

    def mark_documents_generated(self, case_id: str, victim_id: str = "user_demo_772"):
        """Automatically updates document preparation checklist tasks upon generation."""
        tracking = self._get_or_create_tracking(case_id, victim_id)
        now = _utcnow()

        for it in tracking.checklist_items:
            if it.id in ["chk_1h_share_bank", "chk_24h_ack_details"]:
                it.is_completed = True
                it.completed_at = now
                it.completion_source = "AUTOMATIC"

        tracking.timeline.insert(
            0,
            TimelineEvent(
                id=str(uuid.uuid4()),
                title="Complete 5-Document Complaint Pack Generated",
                description="1930 Helpline Script, Cybercrime Portal Draft, Bank Fraud Letter, Freeze Request Draft, and Supporting Evidence Summary compiled.",
                event_type="COMPLAINTS_GENERATED",
                timestamp=now,
                badge_variant="gold"
            )
        )
        tracking.ready_documents = self._build_ready_docs(case_id, tracking.case_number)
        tracking.updated_at = now
        self._save_to_disk()

    def toggle_checklist_item(
        self,
        case_id: str,
        victim_id: str,
        item_id: str,
        is_completed: bool,
        current_user: Optional[UserProfile] = None,
    ) -> CaseTrackingDetail:
        tracking = self.get_case_tracking(case_id, victim_id, current_user=current_user)
        now = _utcnow()
        ordered = sorted(tracking.checklist_items, key=lambda x: x.step_order)

        target_item = next((it for it in ordered if it.id == item_id), None)
        if not target_item:
            raise ValueError(f"Checklist item '{item_id}' not found.")

        if is_completed:
            # Enforce strict guided order: all earlier steps must be completed first
            blocking = next(
                (it for it in ordered if it.step_order < target_item.step_order and not it.is_completed),
                None,
            )
            if blocking is not None:
                raise ChecklistOrderError(
                    f"Please complete Step {blocking.step_order} ('{blocking.title}') before completing Step {target_item.step_order}."
                )

            if target_item.started_at is None:
                target_item.started_at = tracking.created_at
            target_item.is_completed = True
            target_item.completed_at = now
            target_item.elapsed_seconds = max(
                0, int((now - target_item.started_at).total_seconds())
            )
            target_item.completion_source = "MANUAL"
            target_item.is_overdue = False
            target_item.is_locked = False

            # Unlock the next sequential step and start its 30-minute SLA timer
            next_item = next(
                (it for it in ordered if it.step_order == target_item.step_order + 1),
                None,
            )
            if next_item is not None and not next_item.is_completed:
                next_item.started_at = now
                next_item.due_at = now + timedelta(minutes=settings.STEP_REMINDER_MINUTES)
                next_item.is_locked = False
                next_item.is_overdue = False

            # Progress tracking status meaningfully on core steps
            if target_item.id == "chk_10m_1930" and tracking.current_status == TrackingStatus.CASE_INITIALIZED:
                tracking.current_status = TrackingStatus.REPORTED_TO_1930
            elif target_item.id == "chk_1h_portal" and tracking.current_status in [
                TrackingStatus.CASE_INITIALIZED,
                TrackingStatus.REPORTED_TO_1930,
            ]:
                tracking.current_status = TrackingStatus.PORTAL_COMPLAINT_FILED
        else:
            # Prevent unchecking an earlier step while a later step is completed
            later_done = next(
                (it for it in ordered if it.step_order > target_item.step_order and it.is_completed),
                None,
            )
            if later_done is not None:
                raise ChecklistOrderError(
                    f"Step {later_done.step_order} ('{later_done.title}') is already completed. Uncheck later steps first to preserve guided order."
                )

            target_item.is_completed = False
            target_item.completed_at = None
            target_item.elapsed_seconds = None
            target_item.completion_source = "MANUAL"

            # Re-lock subsequent steps
            for it in ordered:
                if it.step_order > target_item.step_order:
                    it.is_locked = True
                    it.started_at = None
                    it.due_at = None
                    it.is_overdue = False

        tracking.updated_at = now
        action_verb = (
            f"Completed Step {target_item.step_order}"
            if is_completed
            else f"Marked Step {target_item.step_order} Incomplete"
        )
        stage_label = target_item.stage.value.replace("_", " ").title()
        elapsed_note = (
            f" Recorded at {now.strftime('%H:%M:%S')} ({target_item.elapsed_seconds}s elapsed)."
            if is_completed and target_item.elapsed_seconds is not None
            else ""
        )

        tracking.timeline.insert(
            0,
            TimelineEvent(
                id=str(uuid.uuid4()),
                title=f"Checklist Action: {action_verb}",
                description=f"[{stage_label}] {target_item.title}{elapsed_note}",
                event_type="CHECKLIST_COMPLETED" if is_completed else "CHECKLIST_RESET",
                timestamp=now,
                badge_variant="emerald" if is_completed else "default"
            )
        )

        self._sync_step_states(tracking, current_user=current_user, evaluate_reminders=False)
        tracking.important_next_actions = self._compute_next_actions(tracking)
        self._save_to_disk()
        return tracking

    def generate_bank_email_draft(
        self,
        case_id: str,
        victim_id: str,
        current_user: Optional[UserProfile] = None,
    ) -> BankEmailDraft:
        """
        Drafts a formal Bank Fraud Alert & Lien Request email pre-populated with
        every extracted/verified transaction parameter and victim contact detail.
        """
        tracking = self.get_case_tracking(case_id, victim_id, current_user=current_user)
        case = dashboard_service.get_case_detail(case_id, victim_id)
        from app.services.verification_service import verification_service
        rep = verification_service.get_or_create_report(case_id)
        victim = self._resolve_victim_profile(tracking, current_user)

        verified_map: Dict[str, Any] = {}
        if rep and rep.verified_fields:
            for f in rep.verified_fields:
                if f.value is not None:
                    verified_map[f.field_key] = f.value

        utr = verified_map.get("transaction_id_utr") or tracking.transaction_id_utr
        amount = verified_map.get("amount") or tracking.amount_lost
        tx_date = verified_map.get("transaction_date") or (
            case.incident_date[:10] if case and case.incident_date else tracking.created_at.strftime("%Y-%m-%d")
        )
        tx_time = verified_map.get("transaction_time") or tracking.created_at.strftime("%H:%M:%S")
        sender_upi = verified_map.get("sender_upi_id")
        sender_bank = verified_map.get("sender_bank") or victim["bank"]
        beneficiary_upi = verified_map.get("beneficiary_upi_id") or tracking.beneficiary_upi_id
        beneficiary_name = verified_map.get("beneficiary_name")
        beneficiary_bank = verified_map.get("beneficiary_bank") or tracking.beneficiary_bank
        beneficiary_account = verified_map.get("beneficiary_account")
        app_used = verified_map.get("app_used") or "UPI App"
        fraudster_phone = (case.fraudster_phone if case else None) or verified_map.get("sender_phone_number")

        victim_bank_info = resolve_bank_contact(sender_bank)
        ben_bank_info = resolve_bank_contact(beneficiary_bank) if beneficiary_bank else None

        to_email = tracking.bank_email_to or victim_bank_info["email"]
        cc_emails: List[str] = []
        if ben_bank_info and ben_bank_info["email"] != to_email:
            cc_emails.append(ben_bank_info["email"])

        amount_str = f"INR {float(amount):,.2f}" if amount else "[AMOUNT PENDING]"
        utr_str = str(utr) if utr else "[12-DIGIT UTR PENDING]"
        vpa_str = str(beneficiary_upi) if beneficiary_upi else "[BENEFICIARY VPA PENDING]"
        ben_bank_str = str(beneficiary_bank) if beneficiary_bank else "[BENEFICIARY BANK PENDING]"

        evidence_names = [ev.file_name for ev in case.evidence_items] if case and case.evidence_items else []
        ncrp_line = tracking.ncrp_acknowledgement_token or "Initiated via 1930 Helpline (Token Pending)"
        incident_summary = (
            case.fraud_description
            if case and case.fraud_description
            else tracking.title
        )

        subject = (
            f"URGENT GOLDEN HOUR FRAUD ALERT & LIEN REQUEST | "
            f"UTR: {utr_str} | {amount_str} | Case {tracking.case_number}"
        )

        body = (
            f"To,\n"
            f"The Nodal Officer / Cyber Fraud Risk Management Desk,\n"
            f"{victim_bank_info['name']}\n\n"
            f"Subject: {subject}\n\n"
            f"Respected Sir/Madam,\n\n"
            f"I am reporting an unauthorized fraudulent UPI debit from my account within the critical Golden Hour window "
            f"and request immediate dispute registration, zero-liability protection under RBI Circular "
            f"DBR.No.Leg.BC.78/09.07.005/2017-18, and urgent inter-bank lien/freeze on the beneficiary funds.\n\n"
            f"=== 1. FRAUD TRANSACTION DETAILS ===\n"
            f"- Case Reference Number : {tracking.case_number}\n"
            f"- 12-Digit UPI UTR/RRN  : {utr_str}\n"
            f"- Disputed Amount       : {amount_str}\n"
            f"- Transaction Date/Time : {tx_date} {tx_time}\n"
            f"- Payment App / Mode    : {app_used}\n"
            f"- Sender Bank / VPA     : {sender_bank}" + (f" ({sender_upi})" if sender_upi else "") + "\n"
            f"- Fraudster UPI ID (VPA): {vpa_str}\n"
            f"- Beneficiary Name      : {beneficiary_name or 'Not disclosed'}\n"
            f"- Beneficiary Bank      : {ben_bank_str}\n"
            f"- Beneficiary Account   : {beneficiary_account or 'Trace via UTR/NPCI switch'}\n"
            f"- Fraudster Phone/Header: {fraudster_phone or 'Not available'}\n"
            f"- 1930 / NCRP Token     : {ncrp_line}\n\n"
            f"=== 2. COMPLAINANT DETAILS ===\n"
            f"- Full Name             : {victim['name']}\n"
            f"- Registered Phone      : {victim['phone']}\n"
            f"- Registered Email      : {victim['email']}\n\n"
            f"=== 3. INCIDENT SUMMARY ===\n"
            f"{incident_summary}\n\n"
            f"=== 4. EVIDENCE PRESERVED ===\n"
            + ("\n".join(f"- {fn}" for fn in evidence_names) if evidence_names else "- Transaction receipt & alert screenshots attached")
            + "\n\n"
            f"=== 5. IMMEDIATE ACTION REQUESTED ===\n"
            f"1. Log an immediate unauthorized UPI fraud dispute Service Request (SR) and share the SR number.\n"
            f"2. Escalate UTR {utr_str} to {ben_bank_str} / NPCI CFCFRS for immediate temporary lien/hold on the defrauded amount.\n"
            f"3. Confirm zero/limited customer liability eligibility as per RBI guidelines.\n\n"
            f"Sincerely,\n"
            f"{victim['name']}\n"
            f"Phone: {victim['phone']}\n"
            f"Email: {victim['email']}\n"
        )

        tx_details = {
            "case_number": tracking.case_number,
            "utr": utr,
            "amount": amount,
            "transaction_date": tx_date,
            "transaction_time": tx_time,
            "app_used": app_used,
            "sender_bank": sender_bank,
            "sender_upi_id": sender_upi,
            "beneficiary_upi_id": beneficiary_upi,
            "beneficiary_name": beneficiary_name,
            "beneficiary_bank": beneficiary_bank,
            "beneficiary_account": beneficiary_account,
            "fraudster_phone": fraudster_phone,
            "ncrp_token": tracking.ncrp_acknowledgement_token,
            "victim_name": victim["name"],
            "victim_phone": victim["phone"],
            "victim_email": victim["email"],
            "evidence_files": evidence_names,
        }

        included = [
            k for k, v in {
                "12-Digit UTR": utr,
                "Disputed Amount": amount,
                "Transaction Date/Time": tx_date,
                "Sender Bank": sender_bank,
                "Beneficiary UPI ID": beneficiary_upi,
                "Beneficiary Bank": beneficiary_bank,
                "Victim Contact": victim["phone"],
            }.items() if v
        ]
        missing = [
            k for k, v in {
                "12-Digit UTR": utr,
                "Disputed Amount": amount,
                "Beneficiary UPI ID": beneficiary_upi,
                "Beneficiary Bank": beneficiary_bank,
            }.items() if not v
        ]

        cc_param = f"&cc={quote(','.join(cc_emails))}" if cc_emails else ""
        mailto_url = (
            f"mailto:{quote(to_email)}"
            f"?subject={quote(subject)}"
            f"{cc_param}"
            f"&body={quote(body)}"
        )

        return BankEmailDraft(
            case_id=tracking.case_id,
            case_number=tracking.case_number,
            to_email=to_email,
            cc_emails=cc_emails,
            subject=subject,
            body=body,
            mailto_url=mailto_url,
            victim_bank=victim_bank_info["name"],
            beneficiary_bank=ben_bank_str,
            transaction_details=tx_details,
            included_fields=included,
            missing_fields=missing,
            email_sent_confirmed=tracking.bank_email_sent,
            email_sent_at=tracking.bank_email_sent_at,
            smtp_configured=reminder_service.is_smtp_configured(),
            delivery_method="SMTP_EMAIL" if reminder_service.is_smtp_configured() else "MAILTO_CLIENT_DRAFT",
        )

    def send_or_confirm_bank_email(
        self,
        case_id: str,
        victim_id: str,
        payload: SendBankEmailRequest,
        current_user: Optional[UserProfile] = None,
    ) -> Dict[str, Any]:
        """
        Dispatches the Bank Fraud Alert Email (via real SMTP if configured & requested,
        or confirms client mailto/manual dispatch), records timestamp, updates timeline,
        and auto-completes the bank alert step if unlocked.
        """
        draft = self.generate_bank_email_draft(case_id, victim_id, current_user=current_user)
        tracking = self.get_case_tracking(case_id, victim_id, current_user=current_user)
        now = _utcnow()

        final_to = (payload.to_email or draft.to_email).strip()
        final_subject = (payload.subject or draft.subject).strip()
        final_body = payload.body or draft.body

        delivery_info = "Confirmed sent via citizen email client (mailto)"
        delivery_method = "CLIENT_MAILTO_CONFIRMED"

        if payload.send_via_smtp and reminder_service.is_smtp_configured():
            ok, msg = reminder_service.send_smtp_email(
                to_email=final_to,
                subject=final_subject,
                body=final_body,
                cc_emails=draft.cc_emails,
            )
            if not ok:
                raise ValueError(msg)
            delivery_info = msg
            delivery_method = "SMTP_EMAIL"

        tracking.bank_email_sent = True
        tracking.bank_email_sent_at = now
        tracking.bank_email_to = final_to
        tracking.updated_at = now

        if tracking.current_status in [TrackingStatus.CASE_INITIALIZED, TrackingStatus.REPORTED_TO_1930]:
            tracking.current_status = TrackingStatus.BANK_DISPUTE_SUBMITTED

        tracking.timeline.insert(
            0,
            TimelineEvent(
                id=str(uuid.uuid4()),
                title=f"Bank Alert Email Sent to {final_to}",
                description=f"[{delivery_method}] Subject: '{final_subject[:100]}'. {delivery_info}.",
                event_type="BANK_EMAIL_SENT",
                timestamp=now,
                badge_variant="emerald",
            ),
        )

        # Auto-complete the active bank-inform / share-bank checklist step if it's unlocked
        if payload.auto_complete_bank_step:
            ordered = sorted(tracking.checklist_items, key=lambda x: x.step_order)
            active_step = next((it for it in ordered if not it.is_completed), None)
            if active_step and active_step.id in ("chk_10m_bank", "chk_1h_share_bank"):
                if active_step.started_at is None:
                    active_step.started_at = tracking.created_at
                active_step.is_completed = True
                active_step.completed_at = now
                active_step.elapsed_seconds = max(0, int((now - active_step.started_at).total_seconds()))
                active_step.completion_source = "AUTOMATIC"
                active_step.is_overdue = False

                next_step = next((it for it in ordered if it.step_order == active_step.step_order + 1), None)
                if next_step and not next_step.is_completed:
                    next_step.started_at = now
                    next_step.due_at = now + timedelta(minutes=settings.STEP_REMINDER_MINUTES)
                    next_step.is_locked = False

        self._sync_step_states(tracking, current_user=current_user, evaluate_reminders=False)
        tracking.important_next_actions = self._compute_next_actions(tracking)
        self._save_to_disk()

        updated_draft = self.generate_bank_email_draft(case_id, victim_id, current_user=current_user)
        updated_draft.to_email = final_to
        updated_draft.subject = final_subject
        updated_draft.body = final_body
        updated_draft.delivery_method = delivery_method

        return {
            "draft": updated_draft,
            "tracking": tracking,
            "delivery_message": delivery_info,
        }

    def check_and_dispatch_reminders(
        self,
        case_id: str,
        victim_id: str,
        current_user: Optional[UserProfile] = None,
    ) -> ReminderSummaryResponse:
        """Runs a live 30-minute SLA check for a case and returns reminder status."""
        tracking = self._get_or_create_tracking(case_id, victim_id)
        self._sync_step_states(tracking, current_user=current_user, evaluate_reminders=False)

        victim = self._resolve_victim_profile(tracking, current_user)
        dispatched = reminder_service.evaluate_case_reminders(
            tracking=tracking,
            recipient_email=victim["email"],
            recipient_phone=victim["phone"],
            sla_minutes=settings.STEP_REMINDER_MINUTES,
        )
        if dispatched:
            self._sync_step_states(tracking, current_user=current_user, evaluate_reminders=False)
            self._save_to_disk()

        all_rems = reminder_service.get_case_reminders(case_id)
        unack = sum(1 for r in all_rems if not r.acknowledged)
        return ReminderSummaryResponse(
            case_id=case_id,
            active_step_sla=tracking.active_step_sla or ActiveStepSlaStatus(),
            reminders=all_rems,
            newly_dispatched_count=len(dispatched),
            unacknowledged_count=unack,
        )

    def demo_advance_step_clock(
        self,
        case_id: str,
        victim_id: str,
        minutes: int = 31,
        current_user: Optional[UserProfile] = None,
    ) -> ReminderSummaryResponse:
        """
        Shifts the active incomplete step's start timestamp backward by `minutes`
        (default 31) so the real 30-minute SLA evaluator immediately detects the
        step as overdue and dispatches a genuine reminder.
        """
        tracking = self.get_case_tracking(case_id, victim_id, current_user=current_user)
        ordered = sorted(tracking.checklist_items, key=lambda x: x.step_order)
        active = next((it for it in ordered if not it.is_completed), None)
        if active is None:
            raise ValueError("All checklist steps are already completed for this case.")

        now = _utcnow()
        active.started_at = now - timedelta(minutes=minutes)
        active.due_at = active.started_at + timedelta(minutes=settings.STEP_REMINDER_MINUTES)
        active.is_overdue = now >= active.due_at
        active.reminder_sent = False
        active.reminder_sent_at = None
        self._save_to_disk()

        return self.check_and_dispatch_reminders(case_id, victim_id, current_user=current_user)

    def evaluate_all_active_reminders(self) -> int:
        """Called periodically by FastAPI background scheduler to send 30-minute overdue reminders."""
        total_sent = 0
        for case_id, tracking in list(self._tracking_store.items()):
            victim = self._resolve_victim_profile(tracking, None)
            self._sync_step_states(tracking, current_user=None, evaluate_reminders=False)
            sent = reminder_service.evaluate_case_reminders(
                tracking=tracking,
                recipient_email=victim["email"],
                recipient_phone=victim["phone"],
                sla_minutes=settings.STEP_REMINDER_MINUTES,
            )
            if sent:
                total_sent += len(sent)
                self._sync_step_states(tracking, current_user=None, evaluate_reminders=False)
                self._save_to_disk()
        return total_sent

    def get_emergency_dashboard(
        self,
        case_id: str,
        victim_id: str,
        current_user: Optional[UserProfile] = None,
    ) -> EmergencyDashboardData:
        tracking = self.get_case_tracking(case_id, victim_id, current_user=current_user)
        
        pending_items = [it for it in tracking.checklist_items if not it.is_completed]
        completed_count = len(tracking.checklist_items) - len(pending_items)
        total_count = len(tracking.checklist_items)
        percentage = int((completed_count / total_count * 100)) if total_count > 0 else 0

        ref_dict = {
            "ncrp_acknowledgement_token": tracking.ncrp_acknowledgement_token,
            "bank_dispute_sr_number": tracking.bank_dispute_sr_number,
            "police_station_ref": tracking.police_station_ref,
            "ncrp_confirmed": "Yes" if tracking.ncrp_submission_confirmed else "Pending User Confirmation",
            "bank_confirmed": "Yes" if tracking.bank_submission_confirmed else "Pending User Confirmation"
        }

        return EmergencyDashboardData(
            case_id=tracking.case_id,
            case_number=tracking.case_number,
            current_status=tracking.current_status,
            complaint_status=tracking.complaint_status,
            complaint_status_updated_at=tracking.complaint_status_updated_at,
            case_created_at=tracking.created_at,
            golden_hour_active=tracking.golden_hour_active,
            incident_timestamp_utc=tracking.incident_timestamp_utc,
            incident_timestamp_confirmed=tracking.incident_timestamp_confirmed,
            transaction_date=tracking.transaction_date,
            transaction_time=tracking.transaction_time,
            complaint_pack_generation_ms=tracking.complaint_pack_generation_ms,
            complaint_pack_generated_at=tracking.complaint_pack_generated_at,
            amount_lost=tracking.amount_lost,
            transaction_id_utr=tracking.transaction_id_utr,
            beneficiary_upi_id=tracking.beneficiary_upi_id,
            important_next_actions=tracking.important_next_actions,
            pending_checklist_items=pending_items,
            completed_checklist_count=completed_count,
            total_checklist_count=total_count,
            completion_percentage=percentage,
            active_step_sla=tracking.active_step_sla,
            ready_documents=tracking.ready_documents,
            follow_up_info=tracking.follow_up_info or self._build_follow_up_info(),
            reference_numbers=ref_dict,
            official_links=DEFAULT_OFFICIAL_LINKS,
            disclaimer=tracking.disclaimer
        )



case_tracking_service = CaseTrackingService()
