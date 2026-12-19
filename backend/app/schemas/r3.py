from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class UpiMatchCaseRef(BaseModel):
    case_id: str
    case_number: str
    title: str
    fraud_category: str
    amount_lost: float
    status: str
    incident_date: Optional[str] = None
    is_sample_data: bool = False


class UpiCheckResponse(BaseModel):
    upi_id: str
    match_count: int
    total_amount_reported: float
    risk_level: str  # CLEAR | WARNING | HIGH | CRITICAL
    summary_message: str
    matching_cases: List[UpiMatchCaseRef] = Field(default_factory=list)


class PatternCluster(BaseModel):
    id: str
    cluster_name: str
    pattern_type: str
    shared_characteristics: List[str] = Field(default_factory=list)
    upi_ids: List[str] = Field(default_factory=list)
    case_ids: List[str] = Field(default_factory=list)
    case_numbers: List[str] = Field(default_factory=list)
    cluster_size: int
    total_amount: float
    severity: str = "HIGH"
    is_new_pattern: bool = False
    detected_at: datetime
    updated_at: datetime


class UnclusteredCaseSummary(BaseModel):
    case_id: str
    case_number: str
    title: str
    fraud_category: str
    beneficiary_upi_id: Optional[str] = None
    amount_lost: float
    reason: str = "Insufficient pattern overlap with existing clusters"


class AwarenessAlert(BaseModel):
    id: str
    pattern_signature: str
    title: str
    summary: str
    recommended_action: str
    severity: str = "HIGH"
    cluster_id: Optional[str] = None
    related_upi_ids: List[str] = Field(default_factory=list)
    related_case_count: int = 0
    is_active: bool = True
    created_at: datetime
    updated_at: datetime


class R3InsightsResponse(BaseModel):
    total_cases_analyzed: int
    sample_case_count: int
    has_sample_data: bool
    clusters: List[PatternCluster] = Field(default_factory=list)
    unclustered_cases: List[UnclusteredCaseSummary] = Field(default_factory=list)
    unclustered_count: int = 0
    newly_detected_patterns: List[PatternCluster] = Field(default_factory=list)
    alerts: List[AwarenessAlert] = Field(default_factory=list)


class ToggleAlertRequest(BaseModel):
    is_active: bool
