from typing import List, Optional, Any
from fastapi import APIRouter, Header, UploadFile, File, Form, HTTPException, status, Response, Query
from app.schemas.common import ApiResponse
from app.schemas.dashboard import (
    FraudCaseSummary,
    FraudCaseDetail,
    CreateCaseRequest,
    ConfirmCaseDetailsRequest
)
from app.schemas.evidence import EvidenceItem, EvidenceCategory
from app.services.dashboard_service import dashboard_service
from app.services.storage_service import storage_service
from app.services.auth_service import auth_service
from app.services.extraction_service import extraction_service
from app.services.verification_service import verification_service
from app.services.case_tracking_service import case_tracking_service

router = APIRouter()


def extract_token(auth_header: Any = None) -> str:
    if isinstance(auth_header, str):
        return auth_header.replace("Bearer ", "").strip()
    return ""


@router.post("", response_model=ApiResponse[FraudCaseDetail])
def create_fraud_case(req: CreateCaseRequest, authorization: Optional[str] = Header(None)):
    """
    Creates a new fraud incident case.
    Associates the case with the authenticated citizen and preserves extracted evidence.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    new_case = dashboard_service.create_case(victim_id, req)

    # Run/save extraction against each attached evidence item
    for ev in new_case.evidence_items:
        ext = extraction_service.extract_evidence(
            case_id=new_case.id,
            evidence_id=ev.id,
            file_path=ev.storage_path,
            file_name=ev.file_name,
            category=ev.category.value if hasattr(ev.category, "value") else str(ev.category)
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
                UserVerificationRequest(user_verified=True, corrections=corrections)
            )

    # Sync verification report if extraction confirmed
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
                citizen_notes="Confirmed during R1 screenshot intake review."
            ),
            user_name=user.full_name if user else "Citizen Complainant"
        )

    # Trigger R3 pattern clustering & awareness alert evaluation for the newly reported case
    try:
        from app.services.r3_service import r3_service
        r3_service.analyze_patterns_and_alerts(persist=True)
    except Exception as exc:
        print(f"[R3] Post-case analysis warning: {exc}")

    return ApiResponse(
        success=True,
        message=f"Fraud case '{new_case.case_number}' initialized successfully.",
        data=new_case
    )


@router.put("/{case_id}/confirm-details", response_model=ApiResponse[FraudCaseDetail])
def confirm_case_details(
    case_id: str,
    req: ConfirmCaseDetailsRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Confirms or updates extracted transaction details and incident UTC timestamp on a fraud case.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    try:
        updated_case = dashboard_service.confirm_case_details(case_id, victim_id, req)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not updated_case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case '{case_id}' not found or access denied."
        )

    # Sync to tracking store if initialized
    case_tracking_service.sync_case_metadata(case_id, updated_case)

    # Sync to verification report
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
                user_corrections=corrections_v
            ),
            user_name=user.full_name if user else "Citizen Complainant"
        )

    return ApiResponse(
        success=True,
        message="Case transaction details and timestamp confirmed.",
        data=updated_case
    )


@router.get("", response_model=ApiResponse[List[FraudCaseSummary]])
def list_user_cases(limit: int = 50, authorization: Optional[str] = Header(None)):
    """Lists all fraud cases for the logged-in citizen."""
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    cases = dashboard_service.get_recent_cases(victim_id, limit=limit)
    return ApiResponse(
        success=True,
        message="Cases retrieved.",
        data=cases
    )


@router.get("/{case_id}", response_model=ApiResponse[FraudCaseDetail])
def get_case_detail(case_id: str, authorization: Optional[str] = Header(None)):
    """Retrieves full case summary, including all attached digital evidence."""
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    case = dashboard_service.get_case_detail(case_id, victim_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case '{case_id}' not found or access denied."
        )

    return ApiResponse(
        success=True,
        message="Case summary retrieved.",
        data=case
    )


@router.post("/{case_id}/evidence", response_model=ApiResponse[EvidenceItem])
async def upload_case_evidence(
    case_id: str,
    file: UploadFile = File(...),
    category: EvidenceCategory = Form(EvidenceCategory.OTHER),
    description: Optional[str] = Form(None),
    authorization: Optional[str] = Header(None)
):
    """
    Uploads and stores digital evidence for a specific fraud case.
    Validates MIME type, enforces 15MB limit, and stores securely in private storage.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    # Verify case exists & user owns it
    case = dashboard_service.get_case_detail(case_id, victim_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case '{case_id}' not found or access denied."
        )

    # Save to private storage
    upload_meta = await storage_service.save_case_evidence(
        file=file,
        case_id=case_id,
        category=category.value
    )

    # Attach to case
    item = dashboard_service.add_evidence(
        case_id=case_id,
        victim_id=victim_id,
        upload_meta=upload_meta,
        category=category,
        description=description
    )

    # Automatically run extraction on newly uploaded evidence
    extraction_service.extract_evidence(
        case_id=case_id,
        evidence_id=item.id,
        file_path=item.storage_path,
        file_name=item.file_name,
        category=category.value
    )

    return ApiResponse(
        success=True,
        message=f"Evidence file '{file.filename}' uploaded and attached to case {case.case_number}.",
        data=item
    )


@router.get("/{case_id}/evidence", response_model=ApiResponse[List[EvidenceItem]])
def list_case_evidence(case_id: str, authorization: Optional[str] = Header(None)):
    """Lists all evidence items attached to the given case."""
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    try:
        items = dashboard_service.get_case_evidence(case_id, victim_id)
        return ApiResponse(
            success=True,
            message="Evidence files loaded.",
            data=items
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/{case_id}/evidence/{evidence_id}", response_model=ApiResponse[bool])
def delete_case_evidence(
    case_id: str,
    evidence_id: str,
    authorization: Optional[str] = Header(None)
):
    """
    Deletes an uploaded evidence item from storage and detaches it from the case.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    try:
        deleted = dashboard_service.delete_evidence(case_id, evidence_id, victim_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Evidence item not found."
            )
        return ApiResponse(
            success=True,
            message="Evidence deleted successfully.",
            data=True
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.get("/{case_id}/evidence/{evidence_id}/preview")
def preview_evidence_file(
    case_id: str,
    evidence_id: str,
    token: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None)
):
    """
    Secure authenticated streaming preview of evidence file.
    Does NOT expose public URLs.
    """
    auth_token = token or extract_token(authorization)
    user = auth_service.get_current_user(auth_token)
    victim_id = user.id if user else "user_demo_772"

    case = dashboard_service.get_case_detail(case_id, victim_id)
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    items = dashboard_service.get_case_evidence(case_id, victim_id)
    target = next((item for item in items if item.id == evidence_id), None)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence item not found")

    content = storage_service.get_file_content(target.storage_path)
    if not content:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File content unavailable")

    return Response(content=content, media_type=target.content_type)
