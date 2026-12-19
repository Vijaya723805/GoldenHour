from typing import Any, Dict, List
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.core.rate_limit import rate_limit
from app.core.rbac import require_victim
from app.schemas.auth import UserProfile
from app.schemas.common import ApiResponse
from app.schemas.evidence import (
    EvidenceAnalysisResponse,
    EvidenceUploadResponse,
    ExtractedTransactionData,
    IntakeAnalysisResult,
    IntakeScreenshotItem,
)
from app.services.audit_service import audit_service
from app.services.claude_service import claude_service
from app.services.ocr_service import ocr_service
from app.services.storage_service import storage_service
from app.services.validation_service import validation_service

router = APIRouter()

# In-memory registry for authenticated victim session uploads
uploaded_evidence_registry: Dict[str, Dict[str, Any]] = {}


@router.post(
    "/upload",
    response_model=ApiResponse[EvidenceUploadResponse],
    dependencies=[Depends(rate_limit("evidence_upload", "RATE_LIMIT_UPLOAD_MAX", 60))],
)
async def upload_evidence(
    file: UploadFile = File(...),
    victim: UserProfile = Depends(require_victim),
):
    """Secure authenticated evidence upload endpoint for Victims."""
    upload_result = await storage_service.save_upload(file)
    upload_result["owner_id"] = victim.id
    evidence_id = upload_result["evidence_id"]

    uploaded_evidence_registry[evidence_id] = upload_result
    storage_service.register_evidence(evidence_id, upload_result)

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="EVIDENCE_UPLOADED",
        resource_type="evidence_file",
        resource_id=evidence_id,
        result="SUCCESS",
        metadata={"file_size": upload_result["file_size"], "content_type": upload_result["content_type"]},
    )

    data = EvidenceUploadResponse(
        evidence_id=evidence_id,
        case_id=upload_result.get("case_id", "intake"),
        filename=upload_result["original_filename"],
        file_size=upload_result["file_size"],
        content_type=upload_result["content_type"] or "application/octet-stream",
        category=upload_result.get("category", "UPI_RECEIPT"),
        storage_location=upload_result["cloud_status"],
        upload_timestamp=str(upload_result.get("timestamp", "")),
    )
    return ApiResponse(success=True, message="Evidence file uploaded securely.", data=data)


@router.post(
    "/analyze/{evidence_id}",
    response_model=ApiResponse[EvidenceAnalysisResponse],
    dependencies=[Depends(rate_limit("ai_extraction", "RATE_LIMIT_EXTRACTION_MAX", 60))],
)
def analyze_evidence(
    evidence_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Extracts transaction parameters from uploaded evidence owned by the authenticated Victim."""
    metadata = uploaded_evidence_registry.get(evidence_id) or storage_service.get_evidence_meta(evidence_id)
    if not metadata:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence item not found.")

    owner_id = metadata.get("owner_id")
    if owner_id and owner_id != victim.id:
        audit_service.record_event(
            actor_user_id=victim.id,
            actor_role=victim.role.value,
            action="CROSS_VICTIM_ACCESS_DENIED",
            resource_type="evidence_file",
            resource_id=evidence_id,
            result="DENIED",
            metadata={"reason": "Attempted AI analysis of another victim's evidence"},
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this evidence file.")

    file_path = metadata["local_path"]

    analysis = claude_service.analyze_evidence(file_path=file_path)
    ocr_result = ocr_service.extract_text(file_path=file_path)

    sanitized_text, redacted = validation_service.inspect_and_sanitize_text(
        f"{analysis['raw_text_summary']} | {ocr_result['text']}"
    )

    tx_dict = analysis["transaction"]
    transaction = ExtractedTransactionData(
        transaction_id_utr=tx_dict.get("transaction_id_utr"),
        amount=tx_dict.get("amount"),
        timestamp=tx_dict.get("timestamp"),
        sender_upi_id=tx_dict.get("sender_upi_id"),
        beneficiary_upi_id=tx_dict.get("beneficiary_upi_id"),
        beneficiary_account=tx_dict.get("beneficiary_account"),
        beneficiary_bank=tx_dict.get("beneficiary_bank"),
        app_used=tx_dict.get("app_used"),
        confidence_score=analysis.get("confidence_score", 0.9),
    )

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="AI_EXTRACTION_RUN",
        resource_type="evidence_file",
        resource_id=evidence_id,
        result="SUCCESS",
    )

    response_data = EvidenceAnalysisResponse(
        evidence_id=evidence_id,
        transaction=transaction,
        detected_category=analysis.get("detected_category", "UNAUTHORIZED_DEBIT"),
        raw_text_summary=sanitized_text,
        redacted_sensitive_data=redacted or analysis.get("redacted_sensitive_data", True),
        security_flags=analysis.get("security_flags", []),
    )

    return ApiResponse(
        success=True,
        message="Evidence analyzed successfully with security redaction.",
        data=response_data,
    )


@router.get("/sample", response_model=ApiResponse[EvidenceAnalysisResponse])
def get_sample_evidence_analysis():
    """Returns static sample extracted fraud transaction evidence for offline demonstration."""
    sample_analysis = claude_service._generate_mock_analysis()
    tx_dict = sample_analysis["transaction"]

    transaction = ExtractedTransactionData(
        transaction_id_utr=tx_dict.get("transaction_id_utr"),
        amount=tx_dict.get("amount"),
        timestamp=tx_dict.get("timestamp"),
        sender_upi_id=tx_dict.get("sender_upi_id"),
        beneficiary_upi_id=tx_dict.get("beneficiary_upi_id"),
        beneficiary_account=tx_dict.get("beneficiary_account"),
        beneficiary_bank=tx_dict.get("beneficiary_bank"),
        app_used=tx_dict.get("app_used"),
        confidence_score=0.96,
    )

    response_data = EvidenceAnalysisResponse(
        evidence_id="sample-demo-evidence-id",
        transaction=transaction,
        detected_category="LOTTERY_REWARD_SCAM",
        raw_text_summary="Payment of Rs 24,500 successful to rewards.claim77@ybl. Ref: 412890563412",
        redacted_sensitive_data=True,
        security_flags=[],
    )
    return ApiResponse(success=True, message="Sample evidence loaded.", data=response_data)


@router.post(
    "/analyze-intake",
    response_model=ApiResponse[IntakeAnalysisResult],
    dependencies=[
        Depends(rate_limit("evidence_upload", "RATE_LIMIT_UPLOAD_MAX", 60)),
        Depends(rate_limit("ai_extraction", "RATE_LIMIT_EXTRACTION_MAX", 60)),
    ],
)
async def analyze_intake_evidence(
    files: List[UploadFile] = File(...),
    victim: UserProfile = Depends(require_victim),
):
    """Authenticated Victim intake analysis endpoint across multiple screenshots."""
    if not files:
        raise HTTPException(status_code=400, detail="At least one evidence screenshot must be provided.")
    if len(files) > 10:
        raise HTTPException(status_code=400, detail="Maximum 10 screenshots per intake request.")

    saved_items = []
    for f in files:
        upload_result = await storage_service.save_upload(f)
        upload_result["owner_id"] = victim.id
        evidence_id = upload_result["evidence_id"]
        uploaded_evidence_registry[evidence_id] = upload_result
        storage_service.register_evidence(evidence_id, upload_result)
        saved_items.append(upload_result)

    intake_result_dict = claude_service.analyze_intake_screenshots(saved_items)

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="AI_INTAKE_ANALYZED",
        resource_type="evidence_intake",
        result="SUCCESS",
        metadata={"file_count": len(saved_items)},
    )

    result = IntakeAnalysisResult(
        incident_title=intake_result_dict["incident_title"],
        scam_category=intake_result_dict["scam_category"],
        incident_description=intake_result_dict["incident_description"],
        transaction_date_time=intake_result_dict.get("transaction_date_time"),
        transaction_date=intake_result_dict.get("transaction_date"),
        transaction_time=intake_result_dict.get("transaction_time"),
        transaction_id_utr=intake_result_dict.get("transaction_id_utr"),
        beneficiary_upi_id=intake_result_dict.get("beneficiary_upi_id"),
        fraudster_phone=intake_result_dict.get("fraudster_phone"),
        suggested_amount=intake_result_dict.get("suggested_amount"),
        app_used=intake_result_dict.get("app_used"),
        beneficiary_bank=intake_result_dict.get("beneficiary_bank"),
        sender_upi_id=intake_result_dict.get("sender_upi_id"),
        sender_name=intake_result_dict.get("sender_name"),
        sender_bank=intake_result_dict.get("sender_bank"),
        beneficiary_name=intake_result_dict.get("beneficiary_name"),
        payer_details=intake_result_dict.get("payer_details"),
        payee_details=intake_result_dict.get("payee_details"),
        fields=intake_result_dict.get("fields", {}),
        conflict_warnings=intake_result_dict.get("conflict_warnings", []),
        quality_warnings=intake_result_dict.get("quality_warnings", []),
        missing_fields=intake_result_dict.get("missing_fields", []),
        low_confidence_fields=intake_result_dict.get("low_confidence_fields", []),
        requires_manual_verification=intake_result_dict.get("requires_manual_verification", False),
        debug_diagnostics=intake_result_dict.get("debug_diagnostics"),
        uploaded_evidence=[
            IntakeScreenshotItem(**it) for it in intake_result_dict.get("uploaded_evidence", [])
        ],
    )

    return ApiResponse(
        success=True,
        message="Intake evidence screenshots analyzed and incident details extracted.",
        data=result,
    )
