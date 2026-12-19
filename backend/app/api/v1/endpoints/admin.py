from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from app.core.rbac import require_admin
from app.db.supabase_client import db_manager
from app.schemas.assistance import AssistanceRequestDetail
from app.schemas.auth import HelperStatus, UserProfile
from app.schemas.common import ApiResponse
from app.services.assistance_service import assistance_service
from app.services.auth_service import auth_service
from app.services.dashboard_service import dashboard_service
from app.services.r3_service import r3_service

router = APIRouter()


class UpdateHelperStatusPayload(BaseModel):
    helper_status: HelperStatus


class UpdateCaseStatusPayload(BaseModel):
    status: str


@router.get("/analytics", response_model=ApiResponse[dict])
def get_admin_analytics(admin: UserProfile = Depends(require_admin)):
    """Admin-only: Real database analytics, daily/weekly trends, R3 clusters, alerts, and helper stats."""
    asst_stats = assistance_service.get_admin_assistance_stats()
    analytics = r3_service.get_admin_analytics(assistance_stats=asst_stats)
    return ApiResponse(
        success=True,
        message="Admin analytics computed from live database records.",
        data=analytics,
    )


@router.get("/cases", response_model=ApiResponse[dict])
def list_admin_cases(
    search: str = Query("", description="Search case number, title, UPI ID, or UTR"),
    category: str = Query("ALL"),
    status_filter: str = Query("ALL"),
    sort_by: str = Query("created_at"),
    sort_dir: str = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    admin: UserProfile = Depends(require_admin),
):
    """Admin-only: Searchable, filterable, sortable, paginated fraud case management table."""
    all_cases = r3_service._load_all_cases()

    if search.strip():
        q = search.strip().lower()
        all_cases = [
            c
            for c in all_cases
            if q in (c.get("case_number") or "").lower()
            or q in (c.get("title") or "").lower()
            or q in (c.get("beneficiary_upi_id") or "").lower()
            or q in (c.get("transaction_id_utr") or "").lower()
            or q in (c.get("fraud_category") or "").lower()
        ]

    if category != "ALL":
        all_cases = [c for c in all_cases if (c.get("fraud_category") or "") == category]

    if status_filter != "ALL":
        all_cases = [c for c in all_cases if (c.get("status") or "") == status_filter]

    reverse = sort_dir.lower() != "asc"
    if sort_by == "amount_lost":
        all_cases.sort(key=lambda c: float(c.get("amount_lost") or 0.0), reverse=reverse)
    elif sort_by == "case_number":
        all_cases.sort(key=lambda c: str(c.get("case_number") or ""), reverse=reverse)
    elif sort_by == "status":
        all_cases.sort(key=lambda c: str(c.get("status") or ""), reverse=reverse)
    else:
        all_cases.sort(key=lambda c: str(c.get("created_at") or c.get("incident_date") or ""), reverse=reverse)

    total = len(all_cases)
    total_pages = max(1, (total + page_size - 1) // page_size)
    start = (page - 1) * page_size
    items = all_cases[start : start + page_size]

    return ApiResponse(
        success=True,
        message=f"Showing {len(items)} of {total} cases.",
        data={
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        },
    )


@router.patch("/cases/{case_id}/status", response_model=ApiResponse[dict])
def update_admin_case_status(
    case_id: str,
    payload: UpdateCaseStatusPayload,
    admin: UserProfile = Depends(require_admin),
):
    """Admin-only: Update case status."""
    updated = False
    if db_manager.is_connected and db_manager.admin_client:
        try:
            res = (
                db_manager.admin_client.table("fraud_cases")
                .update({"status": payload.status})
                .eq("id", case_id)
                .execute()
            )
            if res.data:
                updated = True
        except Exception:
            pass

    if case_id in dashboard_service._cases:
        from app.schemas.dashboard import CaseStatus
        try:
            dashboard_service._cases[case_id].status = CaseStatus(payload.status)
            dashboard_service._save_to_disk()
            updated = True
        except Exception:
            pass

    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")

    return ApiResponse(
        success=True,
        message=f"Case status updated to {payload.status}.",
        data={"case_id": case_id, "status": payload.status},
    )


@router.get("/helpers", response_model=ApiResponse[List[UserProfile]])
def list_helpers_for_admin(admin: UserProfile = Depends(require_admin)):
    """Admin-only: List all Helper accounts with approval & active status."""
    helpers = auth_service.list_helpers()
    return ApiResponse(success=True, message=f"Found {len(helpers)} helper account(s).", data=helpers)


@router.patch("/helpers/{helper_id}/status", response_model=ApiResponse[UserProfile])
def update_helper_approval_status(
    helper_id: str,
    payload: UpdateHelperStatusPayload,
    admin: UserProfile = Depends(require_admin),
):
    """Admin-only: Approve, reject, or deactivate a Helper account."""
    try:
        updated = auth_service.update_helper_status(helper_id, payload.helper_status, admin.id)
        return ApiResponse(
            success=True,
            message=f"Helper status updated to {updated.helper_status.value}.",
            data=updated,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/assistance", response_model=ApiResponse[List[AssistanceRequestDetail]])
def list_all_assistance_for_admin(admin: UserProfile = Depends(require_admin)):
    """Admin-only: Monitor all victim assistance requests, assigned helpers, proposals, and progress."""
    items = assistance_service.list_all_requests_for_admin()
    return ApiResponse(success=True, message=f"Retrieved {len(items)} assistance request(s).", data=items)
