from typing import List
from fastapi import APIRouter, Depends, Query
from app.core.rate_limit import rate_limit
from app.core.rbac import require_victim
from app.schemas.auth import UserProfile
from app.schemas.common import ApiResponse
from app.schemas.dashboard import CreateCaseRequest, DashboardStats, FraudCaseSummary
from app.services.audit_service import audit_service
from app.services.dashboard_service import dashboard_service

router = APIRouter()


@router.get("/stats", response_model=ApiResponse[DashboardStats])
def get_dashboard_stats(victim: UserProfile = Depends(require_victim)):
    stats = dashboard_service.get_user_stats(victim.id)
    return ApiResponse(
        success=True,
        message="Dashboard statistics retrieved.",
        data=stats,
    )


@router.get("/cases", response_model=ApiResponse[List[FraudCaseSummary]])
def get_recent_cases(
    limit: int = Query(10, ge=1, le=100),
    victim: UserProfile = Depends(require_victim),
):
    cases = dashboard_service.get_recent_cases(victim.id, limit=limit)
    return ApiResponse(
        success=True,
        message="Recent fraud cases retrieved.",
        data=cases,
    )


@router.post(
    "/cases",
    response_model=ApiResponse[FraudCaseSummary],
    dependencies=[Depends(rate_limit("case_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def create_new_case(
    req: CreateCaseRequest,
    victim: UserProfile = Depends(require_victim),
):
    new_case = dashboard_service.create_case(victim.id, req)
    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="CASE_CREATED",
        resource_type="fraud_case",
        resource_id=new_case.id,
        result="SUCCESS",
        metadata={"case_number": new_case.case_number, "category": new_case.fraud_category},
    )
    return ApiResponse(
        success=True,
        message="New fraud case initialized.",
        data=new_case,
    )
