from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator
from app.core.security import validate_safe_user_text


class AssistanceStatus(str, Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class CreateAssistanceRequest(BaseModel):
    case_id: str = Field(..., min_length=3, max_length=100)
    victim_message: str = Field(..., min_length=5, max_length=1500)
    urgency_level: str = Field(default="HIGH")

    @field_validator("victim_message")
    @classmethod
    def _clean_msg(cls, v: str) -> str:
        return validate_safe_user_text(v, "Assistance message")

    @field_validator("urgency_level")
    @classmethod
    def _check_urgency(cls, v: str) -> str:
        val = (v or "HIGH").strip().upper()
        if val not in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
            raise ValueError("Invalid urgency_level. Allowed: LOW, MEDIUM, HIGH, CRITICAL.")
        return val


class HelperProposalRequest(BaseModel):
    proposed_actions: str = Field(..., min_length=10, max_length=2500)
    guidance_notes: str = Field(default="", max_length=2000)
    estimated_timeline: str = Field(default="Within 2 hours", max_length=120)

    @field_validator("proposed_actions")
    @classmethod
    def _clean_actions(cls, v: str) -> str:
        return validate_safe_user_text(v, "Proposed actions")

    @field_validator("guidance_notes")
    @classmethod
    def _clean_notes(cls, v: str) -> str:
        return validate_safe_user_text(v, "Guidance notes") if v else ""


class UpdateProgressRequest(BaseModel):
    status: AssistanceStatus
    progress_summary: Optional[str] = Field(None, max_length=1500)
    support_note: Optional[str] = Field(None, max_length=1500)

    @field_validator("progress_summary", "support_note")
    @classmethod
    def _clean_opt_text(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_user_text(v, "Progress note") if v else v


class SendAssistanceMessageRequest(BaseModel):
    message_text: str = Field(..., min_length=1, max_length=2000)

    @field_validator("message_text")
    @classmethod
    def _clean_message(cls, v: str) -> str:
        return validate_safe_user_text(v, "Message text")


class SupportNoteItem(BaseModel):
    id: str
    author_id: str
    author_name: str
    note_text: str
    created_at: datetime


class AssignedHelperSummary(BaseModel):
    id: str
    full_name: str
    email: str
    helper_organization: Optional[str] = None
    helper_specialization: Optional[str] = None


class AssistanceProposal(BaseModel):
    id: str
    request_id: str
    case_id: str
    helper_id: str
    helper_name: str
    proposed_actions: str
    guidance_notes: str = ""
    estimated_timeline: str = "Within 2 hours"
    status: str = "SUBMITTED"
    created_at: datetime
    updated_at: datetime


class AssistanceMessage(BaseModel):
    id: str
    request_id: str
    sender_id: str
    sender_role: str
    sender_name: str
    message_text: str
    created_at: datetime


class AuthorisedCaseView(BaseModel):
    id: str
    case_number: str
    title: str
    fraud_category: str
    fraud_description: str
    amount_lost: float
    transaction_id_utr: Optional[str] = None
    beneficiary_upi_id: Optional[str] = None
    beneficiary_bank: Optional[str] = None
    app_used: Optional[str] = None
    incident_date: Optional[str] = None
    status: str
    golden_hour_active: bool = False
    evidence_count: int = 0
    evidence_items: List[Dict[str, Any]] = Field(default_factory=list)


class AssistanceRequestDetail(BaseModel):
    id: str
    case_id: str
    case_number: str
    case_title: str
    amount_lost: float
    fraud_category: str
    victim_id: str
    victim_name: str
    assigned_helper_id: Optional[str] = None
    assigned_helper: Optional[AssignedHelperSummary] = None
    status: AssistanceStatus
    victim_message: str
    urgency_level: str = "HIGH"
    progress_summary: Optional[str] = None
    support_notes: List[SupportNoteItem] = Field(default_factory=list)
    proposals: List[AssistanceProposal] = Field(default_factory=list)
    messages: List[AssistanceMessage] = Field(default_factory=list)
    rejected_by_helper_ids: List[str] = Field(default_factory=list)
    accepted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    authorised_case: Optional[AuthorisedCaseView] = None
