from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.rate_limit import rate_limit
from app.core.rbac import (
    get_authenticated_user,
    require_approved_helper,
    require_approved_helper_header_or_query,
    require_victim,
)
from app.schemas.assistance import (
    AssistanceRequestDetail,
    AssistanceStatus,
    CreateAssistanceRequest,
    HelperProposalRequest,
    SendAssistanceMessageRequest,
    UpdateProgressRequest,
)
from app.schemas.auth import HelperStatus, UserProfile, UserRole
from app.schemas.common import ApiResponse
from app.services.assistance_service import (
    ConflictError,
    ForbiddenAssistanceError,
    SupabaseStorageError,
    assistance_service,
)
from app.services.audit_service import audit_service

router = APIRouter()


# ----------------------------------------------------------------------
# Victim Assistance Endpoints
# ----------------------------------------------------------------------
@router.post(
    "/requests",
    response_model=ApiResponse[AssistanceRequestDetail],
    dependencies=[Depends(rate_limit("assistance_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def create_assistance_request(
    payload: CreateAssistanceRequest,
    victim: UserProfile = Depends(require_victim),
):
    try:
        req = assistance_service.create_request(victim, payload)
        audit_service.record_event(
            actor_user_id=victim.id,
            actor_role=victim.role.value,
            action="ASSISTANCE_REQUEST_CREATED",
            resource_type="assistance_request",
            resource_id=req.id,
            result="SUCCESS",
            metadata={"case_id": req.case_id, "urgency": req.urgency},
        )
        return ApiResponse(
            success=True,
            message="Assistance request submitted. Approved helpers can now review your case.",
            data=req,
        )
    except ForbiddenAssistanceError as e:
        audit_service.record_event(
            actor_user_id=victim.id,
            actor_role=victim.role.value,
            action="ASSISTANCE_REQUEST_DENIED",
            resource_type="assistance_request",
            resource_id=payload.case_id,
            result="DENIED",
            metadata={"reason": str(e)},
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


@router.get("/my-requests", response_model=ApiResponse[List[AssistanceRequestDetail]])
def list_my_assistance_requests(
    case_id: Optional[str] = Query(None),
    victim: UserProfile = Depends(require_victim),
):
    try:
        items = assistance_service.list_victim_requests(victim.id, case_id=case_id)
        return ApiResponse(success=True, message=f"Retrieved {len(items)} assistance request(s).", data=items)
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


# ----------------------------------------------------------------------
# Helper Dashboard & Workflow Endpoints (Strictly Scoped to Approved Helpers)
# ----------------------------------------------------------------------
@router.get("/helper/overview", response_model=ApiResponse[dict])
def get_helper_overview(helper: UserProfile = Depends(require_approved_helper)):
    try:
        data = assistance_service.get_helper_overview(helper)
        return ApiResponse(success=True, message="Helper overview retrieved.", data=data)
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


@router.get("/helper/requests", response_model=ApiResponse[List[AssistanceRequestDetail]])
def list_helper_requests(helper: UserProfile = Depends(require_approved_helper)):
    try:
        items = assistance_service.list_helper_requests(helper)
        return ApiResponse(success=True, message=f"Retrieved {len(items)} authorised request(s).", data=items)
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


@router.get("/helper/requests/{request_id}", response_model=ApiResponse[AssistanceRequestDetail])
def get_helper_request_detail(
    request_id: str,
    helper: UserProfile = Depends(require_approved_helper),
):
    try:
        detail = assistance_service.get_helper_request_detail(request_id, helper)
        return ApiResponse(success=True, message="Authorised request & case details retrieved.", data=detail)
    except ForbiddenAssistanceError as e:
        audit_service.record_event(
            actor_user_id=helper.id,
            actor_role=helper.role.value,
            action="HELPER_ACCESS_DENIED",
            resource_type="assistance_request",
            resource_id=request_id,
            result="DENIED",
            metadata={"reason": str(e)},
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/helper/requests/{request_id}/evidence/{evidence_id}/preview")
def preview_helper_authorised_evidence(
    request_id: str,
    evidence_id: str,
    helper: UserProfile = Depends(require_approved_helper_header_or_query),
):
    """Strictly scoped evidence preview for an approved helper authorised on the request."""
    try:
        content, media_type = assistance_service.get_helper_evidence_file(request_id, evidence_id, helper)
        audit_service.record_event(
            actor_user_id=helper.id,
            actor_role=helper.role.value,
            action="HELPER_EVIDENCE_ACCESSED",
            resource_type="evidence_file",
            resource_id=evidence_id,
            result="SUCCESS",
            metadata={"request_id": request_id},
        )
        return Response(content=content, media_type=media_type)
    except ForbiddenAssistanceError as e:
        audit_service.record_event(
            actor_user_id=helper.id,
            actor_role=helper.role.value,
            action="HELPER_EVIDENCE_DENIED",
            resource_type="evidence_file",
            resource_id=evidence_id,
            result="DENIED",
            metadata={"request_id": request_id},
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post(
    "/helper/requests/{request_id}/accept",
    response_model=ApiResponse[AssistanceRequestDetail],
    dependencies=[Depends(rate_limit("assistance_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def accept_assistance_request(
    request_id: str,
    helper: UserProfile = Depends(require_approved_helper),
):
    try:
        updated = assistance_service.accept_request(request_id, helper)
        audit_service.record_event(
            actor_user_id=helper.id,
            actor_role=helper.role.value,
            action="ASSISTANCE_REQUEST_ACCEPTED",
            resource_type="assistance_request",
            resource_id=request_id,
            result="SUCCESS",
            metadata={"case_id": updated.case_id},
        )
        return ApiResponse(
            success=True,
            message="Assistance request accepted and assigned to you.",
            data=updated,
        )
    except ForbiddenAssistanceError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post(
    "/helper/requests/{request_id}/reject",
    response_model=ApiResponse[AssistanceRequestDetail],
    dependencies=[Depends(rate_limit("assistance_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def reject_assistance_request(
    request_id: str,
    reason: str = Query("", max_length=500),
    helper: UserProfile = Depends(require_approved_helper),
):
    try:
        updated = assistance_service.reject_request(request_id, helper, reason=reason)
        audit_service.record_event(
            actor_user_id=helper.id,
            actor_role=helper.role.value,
            action="ASSISTANCE_REQUEST_REJECTED",
            resource_type="assistance_request",
            resource_id=request_id,
            result="SUCCESS",
            metadata={"case_id": updated.case_id},
        )
        return ApiResponse(success=True, message="Assistance request declined.", data=updated)
    except ForbiddenAssistanceError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post(
    "/helper/requests/{request_id}/proposal",
    response_model=ApiResponse[AssistanceRequestDetail],
    dependencies=[Depends(rate_limit("assistance_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def submit_helper_proposal(
    request_id: str,
    payload: HelperProposalRequest,
    helper: UserProfile = Depends(require_approved_helper),
):
    try:
        updated = assistance_service.submit_proposal(request_id, helper, payload)
        audit_service.record_event(
            actor_user_id=helper.id,
            actor_role=helper.role.value,
            action="ASSISTANCE_PROPOSAL_SUBMITTED",
            resource_type="assistance_request",
            resource_id=request_id,
            result="SUCCESS",
            metadata={"case_id": updated.case_id},
        )
        return ApiResponse(success=True, message="Action proposal submitted to victim.", data=updated)
    except ForbiddenAssistanceError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch(
    "/helper/requests/{request_id}/progress",
    response_model=ApiResponse[AssistanceRequestDetail],
    dependencies=[Depends(rate_limit("assistance_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def update_assistance_progress(
    request_id: str,
    payload: UpdateProgressRequest,
    helper: UserProfile = Depends(require_approved_helper),
):
    try:
        updated = assistance_service.update_progress(request_id, helper, payload)
        action_name = (
            "ASSISTANCE_COMPLETED"
            if updated.status == AssistanceStatus.COMPLETED
            else "ASSISTANCE_PROGRESS_UPDATED"
        )
        audit_service.record_event(
            actor_user_id=helper.id,
            actor_role=helper.role.value,
            action=action_name,
            resource_type="assistance_request",
            resource_id=request_id,
            result="SUCCESS",
            metadata={"case_id": updated.case_id, "new_status": updated.status.value},
        )
        return ApiResponse(success=True, message="Assistance progress updated.", data=updated)
    except ForbiddenAssistanceError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# ----------------------------------------------------------------------
# Shared Victim <-> Assigned Helper Communication & Notifications
# ----------------------------------------------------------------------
@router.get("/notifications", response_model=ApiResponse[List[Dict[str, Any]]])
def list_assistance_notifications(user: UserProfile = Depends(get_authenticated_user)):
    """Returns real Supabase-derived assistance notifications for Victim or Approved Helper."""
    if user.role == UserRole.HELPER and user.helper_status != HelperStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Approved Helper privileges required.",
        )
    try:
        items = assistance_service.get_notifications(user)
        return ApiResponse(success=True, message=f"Retrieved {len(items)} notification(s).", data=items)
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


@router.post(
    "/requests/{request_id}/messages",
    response_model=ApiResponse[AssistanceRequestDetail],
    dependencies=[Depends(rate_limit("assistance_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def send_assistance_message(
    request_id: str,
    payload: SendAssistanceMessageRequest,
    user: UserProfile = Depends(get_authenticated_user),
):
    try:
        updated = assistance_service.send_message(request_id, user, payload)
        audit_service.record_event(
            actor_user_id=user.id,
            actor_role=user.role.value,
            action="ASSISTANCE_MESSAGE_SENT",
            resource_type="assistance_request",
            resource_id=request_id,
            result="SUCCESS",
            metadata={"case_id": updated.case_id},
        )
        return ApiResponse(success=True, message="Message sent.", data=updated)
    except ForbiddenAssistanceError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except SupabaseStorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
