from fastapi import APIRouter, Depends, HTTPException, status
from app.core.rbac import require_victim, verify_victim_case_ownership
from app.schemas.auth import UserProfile
from app.schemas.common import ApiResponse
from app.schemas.verification import CaseVerificationReport, ConfirmVerificationPayload
from app.services.audit_service import audit_service
from app.services.verification_service import verification_service

router = APIRouter()


@router.post("/cases/{case_id}/verify", response_model=ApiResponse[CaseVerificationReport])
def trigger_case_verification(
    case_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Executes the Smart Evidence Verification Engine across the owning victim's case evidence."""
    verify_victim_case_ownership(case_id, victim, action_label="VERIFY_CASE")

    report = verification_service.verify_case(case_id)
    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="CASE_VERIFICATION_RUN",
        resource_type="fraud_case",
        resource_id=case_id,
        result="SUCCESS",
    )
    return ApiResponse(
        success=True,
        message="Smart evidence verification analysis completed.",
        data=report,
    )


@router.get("/cases/{case_id}/verification", response_model=ApiResponse[CaseVerificationReport])
def get_case_verification(
    case_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Retrieves current verification report for the owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="VIEW_CASE_VERIFICATION")

    report = verification_service.get_or_create_report(case_id)
    return ApiResponse(
        success=True,
        message="Verification report retrieved.",
        data=report,
    )


@router.post("/cases/{case_id}/verification/confirm", response_model=ApiResponse[CaseVerificationReport])
def confirm_case_verification(
    case_id: str,
    payload: ConfirmVerificationPayload,
    victim: UserProfile = Depends(require_victim),
):
    """Citizen confirmation endpoint strictly scoped to the owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="CONFIRM_CASE_VERIFICATION")

    report = verification_service.confirm_case_verification(case_id, payload, victim.full_name)
    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="CASE_VERIFICATION_CONFIRMED",
        resource_type="fraud_case",
        resource_id=case_id,
        result="SUCCESS",
    )
    return ApiResponse(
        success=True,
        message="Case evidence successfully verified and confirmed by citizen.",
        data=report,
    )


@router.get("/test-scenarios/{scenario_type}", response_model=ApiResponse[CaseVerificationReport])
def get_test_verification_scenario(scenario_type: str):
    """Provides access to 4 pre-built synthetic testing scenarios."""
    valid = ["complete", "incomplete", "conflicting", "blurry_duplicate"]
    if scenario_type not in valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid scenario. Choose from {valid}.",
        )

    report = verification_service.get_scenario(scenario_type)
    return ApiResponse(
        success=True,
        message=f"Pre-built '{scenario_type}' verification scenario loaded.",
        data=report,
    )
