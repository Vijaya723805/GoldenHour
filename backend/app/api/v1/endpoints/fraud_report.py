import uuid
from datetime import datetime
from typing import Dict
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.rate_limit import rate_limit
from app.core.rbac import require_victim
from app.schemas.auth import UserProfile
from app.schemas.common import ApiResponse
from app.schemas.fraud_report import (
    ComplaintDocument,
    FraudReportDraftRequest,
    FraudReportResponse,
    ReportStatus,
    TransactionSummary,
)
from app.services.audit_service import audit_service
from app.services.claude_service import claude_service
from app.services.validation_service import validation_service

router = APIRouter()

report_registry: Dict[str, FraudReportResponse] = {}
report_owners: Dict[str, str] = {}


@router.post(
    "/draft",
    response_model=ApiResponse[FraudReportResponse],
    dependencies=[Depends(rate_limit("complaint_generation", "RATE_LIMIT_COMPLAINT_MAX", 60))],
)
def create_complaint_draft(
    request: FraudReportDraftRequest,
    victim: UserProfile = Depends(require_victim),
):
    """Creates an AI-assisted complaint draft scoped to the authenticated Victim."""
    sanitized_desc, _ = validation_service.inspect_and_sanitize_text(request.incident_description)

    victim_info = {
        "victim_name": request.victim_name,
        "victim_phone": request.victim_phone,
        "victim_email": request.victim_email,
        "victim_bank_name": request.victim_bank_name,
        "incident_description": sanitized_desc,
    }

    tx_info = (
        request.transaction.model_dump()
        if request.transaction
        else {
            "transaction_id_utr": "PENDING_VERIFICATION",
            "amount": 0.0,
            "beneficiary_upi_id": "UNKNOWN",
            "app_used": "UPI",
        }
    )

    drafts_dict = claude_service.generate_complaint_draft(victim_info, tx_info)

    complaint_documents = [
        ComplaintDocument(
            format_type="CYBER_CRIME_PORTAL_1930",
            title="Formal Complaint Draft for National Cyber Crime Reporting Portal (cybercrime.gov.in)",
            body_text=drafts_dict["cyber_crime_portal_draft"],
            action_items_for_victim=[
                "Dial 1930 immediately to log transaction acknowledgment with the National Helpline.",
                "Copy this formal text into the Incident Details section on cybercrime.gov.in.",
                "Attach the uploaded screenshot evidence to the portal.",
            ],
        ),
        ComplaintDocument(
            format_type="BANK_NODAL_OFFICER",
            title="Urgent Bank Dispute & Lien Request Letter",
            body_text=drafts_dict["bank_nodal_letter_draft"],
            action_items_for_victim=[
                "Email this letter to your bank's Principal Nodal Officer.",
                "Request immediate communication with the beneficiary bank for a debit freeze.",
                "Keep the bank acknowledgment ticket number safely.",
            ],
        ),
    ]

    report_id = str(uuid.uuid4())
    report_response = FraudReportResponse(
        report_id=report_id,
        status=ReportStatus.REVIEW_PENDING,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        victim_name=request.victim_name,
        victim_phone=request.victim_phone,
        category=request.category,
        transaction=request.transaction,
        complaint_drafts=complaint_documents,
        user_approved=False,
        approval_timestamp=None,
    )

    report_registry[report_id] = report_response
    report_owners[report_id] = victim.id

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="FRAUD_DRAFT_CREATED",
        resource_type="fraud_report",
        resource_id=report_id,
        result="SUCCESS",
        metadata={"category": request.category},
    )

    return ApiResponse(
        success=True,
        message="Complaint draft generated successfully. Ready for user review.",
        data=report_response,
    )


@router.post("/{report_id}/approve", response_model=ApiResponse[FraudReportResponse])
def approve_complaint_draft(
    report_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Owning victim marks their complaint draft as reviewed and approved."""
    report = report_registry.get(report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint report not found")

    if report_owners.get(report_id) != victim.id:
        audit_service.record_event(
            actor_user_id=victim.id,
            actor_role=victim.role.value,
            action="CROSS_VICTIM_ACCESS_DENIED",
            resource_type="fraud_report",
            resource_id=report_id,
            result="DENIED",
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this complaint report.")

    report.user_approved = True
    report.approval_timestamp = datetime.now()
    report.status = ReportStatus.APPROVED_BY_USER
    report.updated_at = datetime.now()

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="FRAUD_DRAFT_APPROVED",
        resource_type="fraud_report",
        resource_id=report_id,
        result="SUCCESS",
    )

    return ApiResponse(
        success=True,
        message="Report approved by user. You can now download or submit this document to authorities.",
        data=report,
    )


@router.get("/sample", response_model=ApiResponse[FraudReportResponse])
def get_sample_report():
    """Returns a static synthetic sample complaint report."""
    tx = TransactionSummary(
        transaction_id_utr="412890563412",
        amount=24500.0,
        timestamp=datetime.now(),
        sender_upi_id="victim.user@okaxis",
        beneficiary_upi_id="rewards.claim77@ybl",
        beneficiary_account="XXXXXX9821",
        beneficiary_bank="YES BANK",
        app_used="PhonePe",
    )
    req = FraudReportDraftRequest(
        victim_name="Rahul Sharma",
        victim_phone="+919876543210",
        victim_email="rahul.sharma@example.com",
        victim_bank_name="Axis Bank",
        incident_description="Received a message claiming cash cashback reward. Clicking the link triggered an unauthorized debit request without consent.",
        category="LOTTERY_REWARD_SCAM",
        evidence_ids=["sample-id"],
        transaction=tx,
    )
    drafts_dict = claude_service.generate_complaint_draft(
        {
            "victim_name": req.victim_name,
            "victim_phone": req.victim_phone,
            "victim_email": req.victim_email,
            "victim_bank_name": req.victim_bank_name,
            "incident_description": req.incident_description,
        },
        tx.model_dump(),
    )
    sample = FraudReportResponse(
        report_id="sample-report-001",
        status=ReportStatus.REVIEW_PENDING,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        victim_name=req.victim_name,
        victim_phone=req.victim_phone,
        category=req.category,
        transaction=tx,
        complaint_drafts=[
            ComplaintDocument(
                format_type="CYBER_CRIME_PORTAL_1930",
                title="Formal Complaint Draft for National Cyber Crime Reporting Portal (cybercrime.gov.in)",
                body_text=drafts_dict["cyber_crime_portal_draft"],
                action_items_for_victim=["Dial 1930 immediately."],
            )
        ],
        user_approved=False,
        approval_timestamp=None,
    )
    return ApiResponse(success=True, message="Sample complaint draft loaded.", data=sample)
