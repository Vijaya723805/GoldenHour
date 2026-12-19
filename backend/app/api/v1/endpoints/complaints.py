import io
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.core.rate_limit import rate_limit
from app.core.rbac import (
    require_victim,
    require_victim_header_or_query,
    verify_victim_case_ownership,
)
from app.schemas.auth import UserProfile
from app.schemas.common import ApiResponse
from app.schemas.complaint import (
    CaseComplaintBundle,
    ComplaintDocType,
    DocumentLanguage,
    GenerateComplaintsRequest,
    GeneratedDocument,
    UpdateComplaintDraftPayload,
)
from app.services.audit_service import audit_service
from app.services.case_tracking_service import case_tracking_service
from app.services.complaint_service import complaint_service
from app.services.pdf_service import pdf_service

router = APIRouter()


@router.post(
    "/cases/{case_id}/generate",
    response_model=ApiResponse[CaseComplaintBundle],
    dependencies=[Depends(rate_limit("complaint_generation", "RATE_LIMIT_COMPLAINT_MAX", 60))],
)
def generate_case_complaints(
    case_id: str,
    req: GenerateComplaintsRequest = GenerateComplaintsRequest(),
    victim: UserProfile = Depends(require_victim),
):
    """Generates structured complaint documents for the owning victim's fraud case."""
    verify_victim_case_ownership(case_id, victim, action_label="GENERATE_COMPLAINTS")

    bundle = complaint_service.get_or_generate_bundle(
        case_id=case_id,
        language=req.language,
        force_regenerate=req.regenerate,
        user=victim,
    )

    case_tracking_service.mark_documents_generated(case_id=case_id, victim_id=victim.id)

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="COMPLAINT_GENERATED",
        resource_type="complaint_bundle",
        resource_id=case_id,
        result="SUCCESS",
        metadata={"language": req.language.value, "document_count": len(bundle.documents)},
    )

    return ApiResponse(
        success=True,
        message=f"5 complaint documents generated in {req.language.value.upper()} ({bundle.generation_duration_seconds:.2f}s).",
        data=bundle,
    )


@router.get("/cases/{case_id}", response_model=ApiResponse[CaseComplaintBundle])
def get_case_complaints(
    case_id: str,
    language: DocumentLanguage = Query(DocumentLanguage.EN),
    victim: UserProfile = Depends(require_victim),
):
    """Retrieves generated complaint documents bundle for the owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="VIEW_COMPLAINTS")

    bundle = complaint_service.get_or_generate_bundle(case_id=case_id, language=language, user=victim)
    return ApiResponse(
        success=True,
        message="Complaint documents bundle retrieved.",
        data=bundle,
    )


@router.put("/cases/{case_id}/{doc_type}", response_model=ApiResponse[GeneratedDocument])
def update_complaint_document(
    case_id: str,
    doc_type: ComplaintDocType,
    payload: UpdateComplaintDraftPayload,
    language: DocumentLanguage = Query(DocumentLanguage.EN),
    victim: UserProfile = Depends(require_victim),
):
    """Allows the owning victim to edit and customize a complaint draft before downloading."""
    verify_victim_case_ownership(case_id, victim, action_label="UPDATE_COMPLAINT_DRAFT")

    try:
        updated_doc = complaint_service.update_document(
            case_id=case_id,
            doc_type=doc_type,
            payload=payload,
            language=language,
            user=victim,
        )
        audit_service.record_event(
            actor_user_id=victim.id,
            actor_role=victim.role.value,
            action="COMPLAINT_DRAFT_UPDATED",
            resource_type="complaint_document",
            resource_id=f"{case_id}:{doc_type.value}",
            result="SUCCESS",
            metadata={"language": language.value},
        )
        return ApiResponse(
            success=True,
            message="Complaint draft successfully updated.",
            data=updated_doc,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/cases/{case_id}/{doc_type}/pdf")
def download_complaint_pdf(
    case_id: str,
    doc_type: ComplaintDocType,
    language: Optional[str] = Query("en"),
    victim: UserProfile = Depends(require_victim_header_or_query),
):
    """Renders and streams a downloadable PDF for the owning victim only."""
    verify_victim_case_ownership(case_id, victim, action_label="DOWNLOAD_COMPLAINT_PDF")

    lang_enum = DocumentLanguage.EN
    if language:
        try:
            lang_enum = DocumentLanguage(language.lower())
        except ValueError:
            lang_enum = DocumentLanguage.EN

    bundle = complaint_service.get_or_generate_bundle(case_id=case_id, language=lang_enum, user=victim)

    doc_key = doc_type.value
    if doc_key not in bundle.documents:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document type '{doc_key}' not found.",
        )

    doc = bundle.documents[doc_key]

    pdf_bytes = pdf_service.generate_complaint_pdf(
        case_number=bundle.case_number,
        doc_type=doc_type,
        title=doc.title,
        content=doc.content,
        structured_fields=doc.structured_fields,
        missing_fields=doc.missing_fields,
        action_items=doc.action_items,
        language=lang_enum,
    )

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="COMPLAINT_PDF_DOWNLOADED",
        resource_type="complaint_pdf",
        resource_id=f"{case_id}:{doc_type.value}",
        result="SUCCESS",
        metadata={"language": lang_enum.value},
    )

    filename = f"{bundle.case_number}_{doc_type.value.lower()}_{lang_enum.value}.pdf"

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )
