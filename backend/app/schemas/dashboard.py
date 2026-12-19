from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
from enum import Enum
from app.core.security import (
    normalize_optional_upi,
    normalize_optional_utr,
    validate_finite_amount,
    validate_optional_date,
    validate_optional_time,
    validate_safe_user_text,
)
from app.schemas.evidence import EvidenceItem


class CaseStatus(str, Enum):
    DRAFT = "DRAFT"
    IN_PREPARATION = "IN_PREPARATION"
    REVIEW_PENDING = "REVIEW_PENDING"
    APPROVED = "APPROVED"
    LIEN_REQUESTED = "LIEN_REQUESTED"
    SUBMITTED_TO_CYBER_CELL = "SUBMITTED_TO_CYBER_CELL"
    RECOVERED = "RECOVERED"
    CLOSED = "CLOSED"


class FraudCaseSummary(BaseModel):
    id: str
    case_number: str
    victim_id: str
    title: str
    fraud_category: str
    transaction_id_utr: Optional[str] = None
    amount_lost: float
    beneficiary_upi_id: Optional[str] = None
    beneficiary_bank: Optional[str] = None
    transaction_date: Optional[str] = None
    transaction_time: Optional[str] = None
    incident_timestamp_utc: Optional[str] = None
    incident_timestamp_confirmed: bool = False
    extraction_confirmed: bool = False
    app_used: Optional[str] = None
    status: CaseStatus
    created_at: datetime
    updated_at: datetime
    golden_hour_active: bool = False
    evidence_count: int = 0


class FraudCaseDetail(FraudCaseSummary):
    fraud_description: str = ""
    incident_date: Optional[str] = None
    preferred_language: str = "en"
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    fraudster_phone: Optional[str] = None
    sender_upi_id: Optional[str] = None
    beneficiary_name: Optional[str] = None
    complaint_pack_generation_ms: Optional[float] = None
    complaint_pack_generated_at: Optional[str] = None
    evidence_items: List[EvidenceItem] = Field(default_factory=list)


class DashboardStats(BaseModel):
    total_cases: int
    cases_in_preparation: int
    submitted_complaints: int
    total_amount_defrauded: float
    total_amount_recovered: float
    active_golden_hour_cases: int


class CreateCaseRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=150)
    fraud_category: str
    fraud_description: str = Field(..., min_length=10, max_length=3000)
    incident_date: Optional[str] = None
    transaction_date: Optional[str] = None
    transaction_time: Optional[str] = None
    incident_timestamp_utc: Optional[str] = None
    incident_timestamp_confirmed: bool = False
    extraction_confirmed: bool = False
    amount_lost: float = Field(default=0.0, ge=0.0)
    transaction_id_utr: Optional[str] = None
    beneficiary_upi_id: Optional[str] = None
    beneficiary_bank: Optional[str] = None
    beneficiary_name: Optional[str] = None
    sender_upi_id: Optional[str] = None
    app_used: Optional[str] = None
    fraudster_phone: Optional[str] = None
    preferred_language: str = "en"
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    evidence_ids: Optional[List[str]] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_user_text(v, "Case title")

    @field_validator("fraud_description")
    @classmethod
    def _clean_desc(cls, v: str) -> str:
        return validate_safe_user_text(v, "Fraud description")

    @field_validator("amount_lost")
    @classmethod
    def _check_amount(cls, v: float) -> float:
        return float(validate_finite_amount(v) or 0.0)

    @field_validator("transaction_id_utr")
    @classmethod
    def _check_utr(cls, v: Optional[str]) -> Optional[str]:
        return normalize_optional_utr(v)

    @field_validator("beneficiary_upi_id", "sender_upi_id")
    @classmethod
    def _check_upi(cls, v: Optional[str]) -> Optional[str]:
        return normalize_optional_upi(v)

    @field_validator("incident_date", "transaction_date", "incident_timestamp_utc")
    @classmethod
    def _check_dates(cls, v: Optional[str]) -> Optional[str]:
        return validate_optional_date(v)

    @field_validator("transaction_time")
    @classmethod
    def _check_time(cls, v: Optional[str]) -> Optional[str]:
        return validate_optional_time(v)

    @field_validator("preferred_language")
    @classmethod
    def _check_lang(cls, v: str) -> str:
        cleaned = (v or "en").strip().lower()
        if cleaned not in ("en", "te", "hi"):
            raise ValueError("Unsupported language. Allowed values: en, te, hi.")
        return cleaned


class ConfirmCaseDetailsRequest(BaseModel):
    transaction_id_utr: Optional[str] = None
    amount_lost: Optional[float] = Field(default=None, ge=0.0)
    transaction_date: Optional[str] = None
    transaction_time: Optional[str] = None
    beneficiary_upi_id: Optional[str] = None
    beneficiary_bank: Optional[str] = None
    incident_timestamp_utc: Optional[str] = None
    incident_timestamp_confirmed: Optional[bool] = None
    extraction_confirmed: Optional[bool] = None

    @field_validator("amount_lost")
    @classmethod
    def _check_amount(cls, v: Optional[float]) -> Optional[float]:
        return validate_finite_amount(v)

    @field_validator("transaction_id_utr")
    @classmethod
    def _check_utr(cls, v: Optional[str]) -> Optional[str]:
        return normalize_optional_utr(v)

    @field_validator("beneficiary_upi_id")
    @classmethod
    def _check_upi(cls, v: Optional[str]) -> Optional[str]:
        return normalize_optional_upi(v)

    @field_validator("transaction_date", "incident_timestamp_utc")
    @classmethod
    def _check_dates(cls, v: Optional[str]) -> Optional[str]:
        return validate_optional_date(v)

    @field_validator("transaction_time")
    @classmethod
    def _check_time(cls, v: Optional[str]) -> Optional[str]:
        return validate_optional_time(v)

