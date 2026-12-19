from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


class ActionStage(str, Enum):
    WITHIN_10_MINUTES = "WITHIN_10_MINUTES"
    WITHIN_1_HOUR = "WITHIN_1_HOUR"
    WITHIN_24_HOURS = "WITHIN_24_HOURS"


class TrackingStatus(str, Enum):
    CASE_INITIALIZED = "CASE_INITIALIZED"
    EVIDENCE_VERIFIED = "EVIDENCE_VERIFIED"
    REPORTED_TO_1930 = "REPORTED_TO_1930"
    BANK_DISPUTE_SUBMITTED = "BANK_DISPUTE_SUBMITTED"
    PORTAL_COMPLAINT_FILED = "PORTAL_COMPLAINT_FILED"
    UNDER_BANK_INVESTIGATION = "UNDER_BANK_INVESTIGATION"
    LIEN_INQUIRY_ACTIVE = "LIEN_INQUIRY_ACTIVE"
    FOLLOW_UP_COMPLETED = "FOLLOW_UP_COMPLETED"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class ComplaintStatus(str, Enum):
    NOT_SUBMITTED = "NOT_SUBMITTED"
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    ACTION_TAKEN = "ACTION_TAKEN"
    RESOLVED = "RESOLVED"
    REJECTED_CLOSED = "REJECTED_CLOSED"


class StatusHistoryItem(BaseModel):
    id: str = Field(default_factory=lambda: str(datetime.now().timestamp()))
    status: str
    status_label: str
    note: Optional[str] = None
    updated_at: datetime = Field(default_factory=datetime.now)
    updated_by: str = "Citizen Complainant"


class EmergencyChecklistItem(BaseModel):
    id: str
    step_order: int = 1
    stage: ActionStage
    title: str
    description: str
    is_completed: bool = False
    started_at: Optional[datetime] = None
    due_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    elapsed_seconds: Optional[int] = None
    completion_source: Optional[str] = None  # "AUTOMATIC" or "MANUAL"
    is_auto_completable: bool = False
    is_locked: bool = False
    is_overdue: bool = False
    reminder_sent: bool = False
    reminder_sent_at: Optional[datetime] = None
    core_action_key: Optional[str] = None  # e.g. CALL_1930, INFORM_BANK, PRESERVE_EVIDENCE, FILE_PORTAL
    action_url: Optional[str] = None
    action_label: Optional[str] = None
    category: Optional[str] = None


class TimelineEvent(BaseModel):
    id: str
    title: str
    description: str
    event_type: str
    timestamp: datetime = Field(default_factory=datetime.now)
    reference_id: Optional[str] = None
    badge_variant: Optional[str] = "default"


class FollowUpNote(BaseModel):
    id: str
    note_text: str
    author: str = "Citizen Complainant"
    category: str = "General Follow-up"
    follow_up_date: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: Optional[datetime] = None



class OfficialLinkItem(BaseModel):
    name: str
    url: str
    category: str
    description: str
    verified: bool = True
    helpline_number: Optional[str] = None
    badge_text: str = "Verified Official"


class ReadyDocumentItem(BaseModel):
    doc_type: str
    title: str
    description: str
    pdf_url: str
    view_url: str
    is_ready: bool = True
    recommended_stage: str = "WITHIN_10_MINUTES"
    status: str = "Ready"
    generated_at: Optional[datetime] = None


class FollowUpInfo(BaseModel):
    primary_bank_name: str
    primary_bank_helpline: str
    bank_fraud_email: str
    cybercrime_helpline: str = "1930"
    cybercrime_portal_url: str = "https://cybercrime.gov.in/"
    next_follow_up_target: Optional[str] = None
    recommended_action: str
    bank_nodal_advisory: str


class BankEmailDraft(BaseModel):
    case_id: str
    case_number: str
    to_email: str
    cc_emails: List[str] = Field(default_factory=list)
    subject: str
    body: str
    mailto_url: str
    victim_bank: str
    beneficiary_bank: Optional[str] = None
    transaction_details: Dict[str, Any] = Field(default_factory=dict)
    included_fields: List[str] = Field(default_factory=list)
    missing_fields: List[str] = Field(default_factory=list)
    email_sent_confirmed: bool = False
    email_sent_at: Optional[datetime] = None
    smtp_configured: bool = False
    delivery_method: Optional[str] = None
    generated_at: datetime = Field(default_factory=datetime.now)


class ReminderNotification(BaseModel):
    id: str
    case_id: str
    case_number: str
    step_id: str
    step_order: int
    step_title: str
    recipient_email: str
    recipient_phone: Optional[str] = None
    channel: str = "IN_APP_ALERT"  # IN_APP_ALERT, SMTP_EMAIL, WEBHOOK
    status: str = "DELIVERED"  # DELIVERED, FAILED
    due_at: datetime
    sent_at: datetime = Field(default_factory=datetime.now)
    minutes_overdue: int = 0
    message: str
    acknowledged: bool = False
    acknowledged_at: Optional[datetime] = None


class ActiveStepSlaStatus(BaseModel):
    active_step_id: Optional[str] = None
    active_step_order: Optional[int] = None
    active_step_title: Optional[str] = None
    core_action_key: Optional[str] = None
    started_at: Optional[datetime] = None
    due_at: Optional[datetime] = None
    seconds_remaining: Optional[int] = None
    minutes_overdue: int = 0
    is_overdue: bool = False
    sla_minutes: int = 30
    all_completed: bool = False


class ReminderSummaryResponse(BaseModel):
    case_id: str
    active_step_sla: ActiveStepSlaStatus
    reminders: List[ReminderNotification] = Field(default_factory=list)
    newly_dispatched_count: int = 0
    unacknowledged_count: int = 0
    checked_at: datetime = Field(default_factory=datetime.now)


class CaseTrackingDetail(BaseModel):
    case_id: str
    case_number: str
    victim_id: str
    title: str
    amount_lost: float
    transaction_id_utr: Optional[str] = None
    beneficiary_upi_id: Optional[str] = None
    beneficiary_bank: Optional[str] = None
    current_status: TrackingStatus
    complaint_status: ComplaintStatus = ComplaintStatus.NOT_SUBMITTED
    complaint_status_updated_at: Optional[datetime] = None
    status_history: List[StatusHistoryItem] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    golden_hour_active: bool = False
    incident_timestamp_utc: Optional[str] = None
    incident_timestamp_confirmed: bool = False
    transaction_date: Optional[str] = None
    transaction_time: Optional[str] = None
    complaint_pack_generation_ms: Optional[float] = None
    complaint_pack_generated_at: Optional[str] = None
    
    # Official Reference Numbers added manually by citizen
    ncrp_acknowledgement_token: Optional[str] = None
    ncrp_submission_confirmed: bool = False
    bank_dispute_sr_number: Optional[str] = None
    bank_submission_confirmed: bool = False
    police_station_ref: Optional[str] = None
    submission_confirmed_at: Optional[datetime] = None

    # R2 Bank Alert Email & 30-Minute SLA Tracking
    bank_email_sent: bool = False
    bank_email_sent_at: Optional[datetime] = None
    bank_email_to: Optional[str] = None
    active_step_sla: Optional[ActiveStepSlaStatus] = None
    reminders: List[ReminderNotification] = Field(default_factory=list)

    checklist_items: List[EmergencyChecklistItem] = Field(default_factory=list)
    timeline: List[TimelineEvent] = Field(default_factory=list)
    follow_up_notes: List[FollowUpNote] = Field(default_factory=list)
    ready_documents: List[ReadyDocumentItem] = Field(default_factory=list)
    follow_up_info: Optional[FollowUpInfo] = None
    important_next_actions: List[str] = Field(default_factory=list)

    disclaimer: str = (
        "IMPORTANT LEGAL NOTICE: These action stages represent recommended response targets to maximize recovery chances, "
        "not guaranteed legal deadlines. GoldenHour does not claim complaints have been submitted unless confirmed by the user. "
        "Only banks and authorized authorities decide on freezing funds or recovering transactions."
    )


class EmergencyDashboardData(BaseModel):
    case_id: str
    case_number: str
    current_status: TrackingStatus
    complaint_status: ComplaintStatus = ComplaintStatus.NOT_SUBMITTED
    complaint_status_updated_at: Optional[datetime] = None
    case_created_at: datetime
    golden_hour_active: bool
    incident_timestamp_utc: Optional[str] = None
    incident_timestamp_confirmed: bool = False
    transaction_date: Optional[str] = None
    transaction_time: Optional[str] = None
    complaint_pack_generation_ms: Optional[float] = None
    complaint_pack_generated_at: Optional[str] = None
    amount_lost: float
    transaction_id_utr: Optional[str] = None
    beneficiary_upi_id: Optional[str] = None
    important_next_actions: List[str]
    pending_checklist_items: List[EmergencyChecklistItem]
    completed_checklist_count: int
    total_checklist_count: int
    completion_percentage: int
    active_step_sla: Optional[ActiveStepSlaStatus] = None
    ready_documents: List[ReadyDocumentItem]
    follow_up_info: FollowUpInfo
    reference_numbers: Dict[str, Optional[str]]
    official_links: List[OfficialLinkItem]
    disclaimer: str


class AddNoteRequest(BaseModel):
    note_text: str = Field(..., min_length=2, max_length=1500)
    category: Optional[str] = "General Follow-up"
    follow_up_date: Optional[str] = None


class EditNoteRequest(BaseModel):
    note_text: str = Field(..., min_length=2, max_length=1500)
    category: Optional[str] = "General Follow-up"
    follow_up_date: Optional[str] = None


class UpdateReferenceNumbersRequest(BaseModel):
    ncrp_token: Optional[str] = None
    bank_sr_number: Optional[str] = None
    police_ref: Optional[str] = None
    confirm_ncrp_submitted: Optional[bool] = None
    confirm_bank_submitted: Optional[bool] = None


class UpdateTrackingStatusRequest(BaseModel):
    status: TrackingStatus
    status_change_note: Optional[str] = None


class UpdateComplaintStatusRequest(BaseModel):
    status: ComplaintStatus
    note: Optional[str] = None


class ToggleChecklistItemRequest(BaseModel):
    is_completed: bool


class SendBankEmailRequest(BaseModel):
    to_email: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None
    send_via_smtp: bool = False
    auto_complete_bank_step: bool = True


class DemoAdvanceClockRequest(BaseModel):
    minutes: int = Field(default=31, ge=1, le=1440)

