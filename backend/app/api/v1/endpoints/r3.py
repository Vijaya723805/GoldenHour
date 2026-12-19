from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.core.rbac import get_authenticated_user, require_admin
from app.schemas.auth import UserProfile
from app.schemas.common import ApiResponse
from app.schemas.r3 import (
    AwarenessAlert,
    R3InsightsResponse,
    ToggleAlertRequest,
    UpiCheckResponse,
)
from app.services.audit_service import audit_service
from app.services.r3_service import r3_service

router = APIRouter()


@router.get("/check-upi", response_model=ApiResponse[UpiCheckResponse])
def check_payee_upi(
    upi_id: str = Query(..., min_length=3, description="Payee UPI ID to check against prior fraud reports"),
    exclude_case_id: Optional[str] = Query(None),
    user: UserProfile = Depends(get_authenticated_user),
):
    """R3.1: Check a payee UPI ID against previous fraud reports (matching count & case references)."""
    result = r3_service.check_payee_upi(upi_id=upi_id, exclude_case_id=exclude_case_id)
    return ApiResponse(
        success=True,
        message=result.summary_message,
        data=result,
    )


@router.get("/alerts", response_model=ApiResponse[list[AwarenessAlert]])
def get_active_awareness_alerts(
    include_inactive: bool = Query(False),
    user: UserProfile = Depends(get_authenticated_user),
):
    """Returns R3 fraud awareness alerts. Non-admin users only see active alerts."""
    active_only = True if user.role.value != "ADMIN" else not include_inactive
    alerts = r3_service.get_awareness_alerts(active_only=active_only)
    return ApiResponse(
        success=True,
        message=f"Retrieved {len(alerts)} awareness alert(s).",
        data=alerts,
    )


@router.get("/insights", response_model=ApiResponse[R3InsightsResponse])
def get_r3_insights(admin: UserProfile = Depends(require_admin)):
    """Admin-only: Full R3 clustering insights, unclustered cases, and alert history."""
    insights = r3_service.analyze_patterns_and_alerts(persist=True)
    return ApiResponse(
        success=True,
        message="R3 fraud pattern insights computed from database records.",
        data=insights,
    )


@router.post("/analyze", response_model=ApiResponse[R3InsightsResponse])
def trigger_r3_analysis(admin: UserProfile = Depends(require_admin)):
    """Admin-only: Re-runs R3 clustering and deduplicated awareness alert generation."""
    insights = r3_service.analyze_patterns_and_alerts(persist=True)
    audit_service.record_event(
        actor_user_id=admin.id,
        actor_role=admin.role.value,
        action="R3_CLUSTERING_RUN",
        resource_type="r3_analytics",
        result="SUCCESS",
        metadata={"cases_analyzed": insights.total_cases_analyzed, "clusters_count": len(insights.clusters)},
    )
    return ApiResponse(
        success=True,
        message=f"Analyzed {insights.total_cases_analyzed} cases into {len(insights.clusters)} clusters.",
        data=insights,
    )


@router.post("/seed-sample-cases", response_model=ApiResponse[dict])
def seed_r3_sample_cases(admin: UserProfile = Depends(require_admin)):
    """Admin-only: Seeds 30 realistic sample fraud cases into the database for R3 pattern analysis."""
    summary = r3_service.seed_sample_cases()
    audit_service.record_event(
        actor_user_id=admin.id,
        actor_role=admin.role.value,
        action="R3_SAMPLE_CASES_SEEDED",
        resource_type="r3_analytics",
        result="SUCCESS",
        metadata={"seeded_new_cases": summary.get("seeded_new_cases", 0), "duplicate_prevented": summary.get("duplicate_prevented", False)},
    )
    if summary.get("duplicate_prevented"):
        msg = (
            f"All {summary.get('already_seeded_count', 30)} sample cases already exist "
            f"(duplicate seeding prevented); {summary['clusters_detected']} clusters active."
        )
    else:
        msg = f"Seeded {summary['seeded_new_cases']} sample cases; {summary['clusters_detected']} clusters detected."
    return ApiResponse(
        success=True,
        message=msg,
        data=summary,
    )


@router.patch("/alerts/{alert_id}", response_model=ApiResponse[AwarenessAlert])
def toggle_awareness_alert(
    alert_id: str,
    payload: ToggleAlertRequest,
    admin: UserProfile = Depends(require_admin),
):
    """Admin-only: Activate or archive an R3 awareness alert."""
    updated = r3_service.toggle_alert_status(alert_id, payload.is_active)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Awareness alert not found.")
    audit_service.record_event(
        actor_user_id=admin.id,
        actor_role=admin.role.value,
        action="R3_ALERT_STATUS_CHANGED",
        resource_type="awareness_alert",
        resource_id=alert_id,
        result="SUCCESS",
        metadata={"is_active": updated.is_active},
    )
    return ApiResponse(
        success=True,
        message=f"Alert {'activated' if updated.is_active else 'archived'}.",
        data=updated,
    )
