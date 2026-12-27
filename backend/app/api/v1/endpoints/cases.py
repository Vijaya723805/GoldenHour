from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from app.core.rate_limit import rate_limit
from app.core.rbac import require_victim, require_victim_header_or_query, verify_victim_case_ownership
from app.schemas.auth import UserProfile
from app.schemas.common import ApiResponse
from app.schemas.dashboard import (
    ConfirmCaseDetailsRequest,
    CreateCaseRequest,
    FraudCaseDetail,
    FraudCaseSummary,
)
from app.schemas.evidence import EvidenceCategory, EvidenceItem
from app.services.audit_service import audit_service
from app.services.case_tracking_service import case_tracking_service
from app.services.dashboard_service import dashboard_service
from app.services.extraction_service import extraction_service
from app.services.storage_service import storage_service
from app.services.verification_service import verification_service

router = APIRouter()


@router.post(
    "",
    response_model=ApiResponse[FraudCaseDetail],
    dependencies=[Depends(rate_limit("case_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def create_fraud_case(
    req: CreateCaseRequest,
    victim: UserProfile = Depends(require_victim),
):
    """
    Creates a new fraud incident case strictly bound to the authenticated victim.
    """
    new_case = dashboard_service.create_case(victim.id, req)

    from app.services import intake_cache
    for ev in new_case.evidence_items:
        extraction_service.extract_evidence(
            case_id=new_case.id,
            evidence_id=ev.id,
            file_path=ev.storage_path,
            file_name=ev.file_name,
            prior_analysis=intake_cache.take(victim.id, ev.id, ev.storage_path),
            category=ev.category.value if hasattr(ev.category, "value") else str(ev.category),
        )
        if req.extraction_confirmed:
            from app.schemas.extraction import UserVerificationRequest

            corrections = {}
            if req.transaction_id_utr:
                corrections["transaction_id_utr"] = req.transaction_id_utr
            if req.amount_lost:
                corrections["amount"] = req.amount_lost
            if req.transaction_date:
                corrections["transaction_date"] = req.transaction_date
            if req.transaction_time:
                corrections["transaction_time"] = req.transaction_time
            if req.beneficiary_upi_id:
                corrections["beneficiary_upi_id"] = req.beneficiary_upi_id
            if req.beneficiary_bank:
                corrections["beneficiary_bank"] = req.beneficiary_bank
            extraction_service.verify_and_correct_extraction(
                ev.id,
                UserVerificationRequest(user_verified=True, corrections=corrections),
            )

    if req.extraction_confirmed:
        from app.schemas.verification import ConfirmVerificationPayload

        corrections_v = {}
        if req.transaction_id_utr:
            corrections_v["transaction_id_utr"] = req.transaction_id_utr
        if req.amount_lost:
            corrections_v["amount"] = req.amount_lost
        if req.transaction_date:
            corrections_v["transaction_date"] = req.transaction_date
        if req.transaction_time:
            corrections_v["transaction_time"] = req.transaction_time
        if req.beneficiary_upi_id:
            corrections_v["beneficiary_upi_id"] = req.beneficiary_upi_id
        if req.beneficiary_bank:
            corrections_v["beneficiary_bank"] = req.beneficiary_bank
        verification_service.confirm_case_verification(
            case_id=new_case.id,
            payload=ConfirmVerificationPayload(
                is_confirmed=True,
                user_corrections=corrections_v,
                citizen_notes="Confirmed during R1 screenshot intake review.",
            ),
            user_name=victim.full_name,
        )

    try:
        from app.services.r3_service import r3_service

        r3_service.analyze_patterns_and_alerts(persist=True)
    except Exception as exc:
        print(f"[R3] Post-case analysis warning: {exc}")

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="CASE_CREATED",
        resource_type="fraud_case",
        resource_id=new_case.id,
        result="SUCCESS",
        metadata={
            "case_number": new_case.case_number,
            "category": new_case.fraud_category,
            "evidence_count": new_case.evidence_count,
        },
    )

    return ApiResponse(
        success=True,
        message=f"Fraud case '{new_case.case_number}' initialized successfully.",
        data=new_case,
    )


@router.put("/{case_id}/confirm-details", response_model=ApiResponse[FraudCaseDetail])
def confirm_case_details(
    case_id: str,
    req: ConfirmCaseDetailsRequest,
    victim: UserProfile = Depends(require_victim),
):
    """Confirms or updates extracted transaction details and incident UTC timestamp on victim's own case."""
    verify_victim_case_ownership(case_id, victim, action_label="CONFIRM_CASE_DETAILS")

    try:
        updated_case = dashboard_service.confirm_case_details(case_id, victim.id, req)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not updated_case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case '{case_id}' not found.")

    case_tracking_service.sync_case_metadata(case_id, updated_case)

    from app.schemas.verification import ConfirmVerificationPayload

    corrections_v = {}
    if updated_case.transaction_id_utr:
        corrections_v["transaction_id_utr"] = updated_case.transaction_id_utr
    if updated_case.amount_lost:
        corrections_v["amount"] = updated_case.amount_lost
    if updated_case.transaction_date:
        corrections_v["transaction_date"] = updated_case.transaction_date
    if updated_case.transaction_time:
        corrections_v["transaction_time"] = updated_case.transaction_time
    if updated_case.beneficiary_upi_id:
        corrections_v["beneficiary_upi_id"] = updated_case.beneficiary_upi_id
    if updated_case.beneficiary_bank:
        corrections_v["beneficiary_bank"] = updated_case.beneficiary_bank
    if corrections_v:
        verification_service.confirm_case_verification(
            case_id=case_id,
            payload=ConfirmVerificationPayload(
                is_confirmed=bool(updated_case.extraction_confirmed),
                user_corrections=corrections_v,
            ),
            user_name=victim.full_name,
        )

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="CASE_DETAILS_CONFIRMED",
        resource_type="fraud_case",
        resource_id=case_id,
        result="SUCCESS",
        metadata={"case_number": updated_case.case_number},
    )

    return ApiResponse(
        success=True,
        message="Case transaction details and timestamp confirmed.",
        data=updated_case,
    )


@router.get("", response_model=ApiResponse[List[FraudCaseSummary]])
def list_user_cases(
    limit: int = Query(50, ge=1, le=200),
    victim: UserProfile = Depends(require_victim),
):
    """Lists all fraud cases owned by the logged-in victim."""
    cases = dashboard_service.get_recent_cases(victim.id, limit=limit)
    return ApiResponse(
        success=True,
        message="Cases retrieved.",
        data=cases,
    )


@router.get("/{case_id}", response_model=ApiResponse[FraudCaseDetail])
def get_case_detail(
    case_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Retrieves full case summary strictly for the owning victim."""
    case = verify_victim_case_ownership(case_id, victim, action_label="VIEW_CASE_DETAIL")
    return ApiResponse(
        success=True,
        message="Case summary retrieved.",
        data=case,
    )


@router.post(
    "/{case_id}/evidence",
    response_model=ApiResponse[EvidenceItem],
    dependencies=[Depends(rate_limit("evidence_upload", "RATE_LIMIT_UPLOAD_MAX", 60))],
)
async def upload_case_evidence(
    case_id: str,
    file: UploadFile = File(...),
    category: EvidenceCategory = Form(EvidenceCategory.OTHER),
    description: Optional[str] = Form(None),
    victim: UserProfile = Depends(require_victim),
):
    """Uploads and stores digital evidence for the owning victim's fraud case."""
    case = verify_victim_case_ownership(case_id, victim, action_label="UPLOAD_CASE_EVIDENCE")

    upload_meta = await storage_service.save_case_evidence(
        file=file,
        case_id=case_id,
        category=category.value,
    )

    item = dashboard_service.add_evidence(
        case_id=case_id,
        victim_id=victim.id,
        upload_meta=upload_meta,
        category=category,
        description=description,
    )

    extraction_service.extract_evidence(
        case_id=case_id,
        evidence_id=item.id,
        file_path=item.storage_path,
        file_name=item.file_name,
        category=category.value,
    )

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="EVIDENCE_UPLOADED",
        resource_type="evidence_file",
        resource_id=item.id,
        result="SUCCESS",
        metadata={"case_id": case_id, "category": category.value, "file_size_bytes": item.file_size_bytes},
    )

    return ApiResponse(
        success=True,
        message=f"Evidence file '{file.filename}' uploaded and attached to case {case.case_number}.",
        data=item,
    )


@router.get("/{case_id}/evidence", response_model=ApiResponse[List[EvidenceItem]])
def list_case_evidence(
    case_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Lists all evidence items attached to the victim's own case."""
    verify_victim_case_ownership(case_id, victim, action_label="LIST_CASE_EVIDENCE")
    items = dashboard_service.get_case_evidence(case_id, victim.id)
    return ApiResponse(
        success=True,
        message="Evidence files loaded.",
        data=items,
    )


@router.delete("/{case_id}/evidence/{evidence_id}", response_model=ApiResponse[bool])
def delete_case_evidence(
    case_id: str,
    evidence_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Deletes an uploaded evidence item from storage and detaches it from the owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="DELETE_CASE_EVIDENCE")
    try:
        deleted = dashboard_service.delete_evidence(case_id, evidence_id, victim.id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence item not found.")
        audit_service.record_event(
            actor_user_id=victim.id,
            actor_role=victim.role.value,
            action="EVIDENCE_DELETED",
            resource_type="evidence_file",
            resource_id=evidence_id,
            result="SUCCESS",
            metadata={"case_id": case_id},
        )
        return ApiResponse(success=True, message="Evidence deleted successfully.", data=True)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.get("/{case_id}/evidence/{evidence_id}/preview")
def preview_evidence_file(
    case_id: str,
    evidence_id: str,
    victim: UserProfile = Depends(require_victim_header_or_query),
):
    """Secure authenticated streaming preview of evidence file for owning victim only."""
    verify_victim_case_ownership(case_id, victim, action_label="PREVIEW_EVIDENCE")

    items = dashboard_service.get_case_evidence(case_id, victim.id)
    target = next((item for item in items if item.id == evidence_id), None)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence item not found")

    content = storage_service.get_file_content(target.storage_path)
    if not content:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File content unavailable")

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="EVIDENCE_ACCESSED",
        resource_type="evidence_file",
        resource_id=evidence_id,
        result="SUCCESS",
        metadata={"case_id": case_id},
    )

    return Response(content=content, media_type=target.content_type)
