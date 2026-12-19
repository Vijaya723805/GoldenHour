from typing import Any, List
from fastapi import APIRouter, Body, Depends, HTTPException, status

from app.core.rate_limit import rate_limit
from app.core.rbac import require_victim, verify_victim_case_ownership
from app.schemas.auth import UserProfile
from app.schemas.case_tracking import (
    AddNoteRequest,
    BankEmailDraft,
    CaseTrackingDetail,
    DemoAdvanceClockRequest,
    EditNoteRequest,
    EmergencyDashboardData,
    OfficialLinkItem,
    ReminderNotification,
    ReminderSummaryResponse,
    SendBankEmailRequest,
    ToggleChecklistItemRequest,
    UpdateComplaintStatusRequest,
    UpdateReferenceNumbersRequest,
    UpdateTrackingStatusRequest,
)
from app.schemas.common import ApiResponse
from app.services.audit_service import audit_service
from app.services.case_tracking_service import (
    ChecklistOrderError,
    DEFAULT_OFFICIAL_LINKS,
    case_tracking_service,
)
from app.services.reminder_service import reminder_service

router = APIRouter()


@router.get("/cases/{case_id}", response_model=ApiResponse[CaseTrackingDetail])
def get_case_tracking_detail(
    case_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Module 7: Retrieves tracking details, checklist, timeline, notes, and documents for owning victim."""
    verify_victim_case_ownership(case_id, victim, action_label="VIEW_CASE_TRACKING")
    tracking = case_tracking_service.get_case_tracking(case_id, victim.id, current_user=victim)
    return ApiResponse(
        success=True,
        message=f"Tracking details loaded for case '{tracking.case_number}'.",
        data=tracking,
    )


@router.get("/cases/{case_id}/dashboard", response_model=ApiResponse[EmergencyDashboardData])
def get_emergency_dashboard(
    case_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Module 7: Real-time emergency dashboard strictly scoped to owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="VIEW_EMERGENCY_DASHBOARD")
    data = case_tracking_service.get_emergency_dashboard(case_id, victim.id, current_user=victim)
    return ApiResponse(
        success=True,
        message="Emergency dashboard data loaded.",
        data=data,
    )


@router.put(
    "/cases/{case_id}/reference-numbers",
    response_model=ApiResponse[CaseTrackingDetail],
    dependencies=[Depends(rate_limit("case_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def update_reference_numbers(
    case_id: str,
    payload: UpdateReferenceNumbersRequest,
    victim: UserProfile = Depends(require_victim),
):
    """Allows the owning victim to manually log 1930 NCRP / Bank SR / Police references."""
    verify_victim_case_ownership(case_id, victim, action_label="UPDATE_REFERENCE_NUMBERS")
    tracking = case_tracking_service.update_reference_numbers(
        case_id=case_id,
        victim_id=victim.id,
        ncrp_token=payload.ncrp_token,
        bank_sr_number=payload.bank_sr_number,
        police_ref=payload.police_ref,
        confirm_ncrp_submitted=payload.confirm_ncrp_submitted,
        confirm_bank_submitted=payload.confirm_bank_submitted,
    )
    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="CASE_REFERENCES_UPDATED",
        resource_type="case_tracking",
        resource_id=case_id,
        result="SUCCESS",
    )
    return ApiResponse(
        success=True,
        message="Official complaint reference numbers saved.",
        data=tracking,
    )


@router.put(
    "/cases/{case_id}/status",
    response_model=ApiResponse[CaseTrackingDetail],
    dependencies=[Depends(rate_limit("case_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def update_case_status(
    case_id: str,
    payload: UpdateTrackingStatusRequest,
    victim: UserProfile = Depends(require_victim),
):
    """Updates follow-up status for the owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="UPDATE_TRACKING_STATUS")
    tracking = case_tracking_service.update_tracking_status(
        case_id=case_id,
        victim_id=victim.id,
        new_status=payload.status,
        note=payload.status_change_note,
    )
    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="CASE_TRACKING_STATUS_UPDATED",
        resource_type="case_tracking",
        resource_id=case_id,
        result="SUCCESS",
        metadata={"status": payload.status.value},
    )
    return ApiResponse(
        success=True,
        message=f"Case status updated to '{payload.status.value}'.",
        data=tracking,
    )


@router.put(
    "/cases/{case_id}/complaint-status",
    response_model=ApiResponse[CaseTrackingDetail],
    dependencies=[Depends(rate_limit("case_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def update_complaint_status_endpoint(
    case_id: str,
    payload: UpdateComplaintStatusRequest,
    victim: UserProfile = Depends(require_victim),
):
    """Manually updates formal complaint status on the owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="UPDATE_COMPLAINT_STATUS")
    tracking = case_tracking_service.update_complaint_status(
        case_id=case_id,
        victim_id=victim.id,
        status=payload.status,
        note=payload.note,
    )
    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="CASE_COMPLAINT_STATUS_UPDATED",
        resource_type="case_tracking",
        resource_id=case_id,
        result="SUCCESS",
        metadata={"status": payload.status.value},
    )
    return ApiResponse(
        success=True,
        message=f"Complaint status successfully updated to '{payload.status.value}'.",
        data=tracking,
    )


@router.post(
    "/cases/{case_id}/notes",
    response_model=ApiResponse[CaseTrackingDetail],
    dependencies=[Depends(rate_limit("case_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def add_follow_up_note(
    case_id: str,
    payload: AddNoteRequest,
    victim: UserProfile = Depends(require_victim),
):
    """Adds a follow-up note to the owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="ADD_FOLLOWUP_NOTE")
    tracking = case_tracking_service.add_follow_up_note(
        case_id=case_id,
        victim_id=victim.id,
        note_text=payload.note_text,
        category=payload.category or "General Follow-up",
        follow_up_date=payload.follow_up_date,
    )
    return ApiResponse(
        success=True,
        message="Follow-up note logged successfully.",
        data=tracking,
    )


@router.put("/cases/{case_id}/notes/{note_id}", response_model=ApiResponse[CaseTrackingDetail])
def edit_follow_up_note(
    case_id: str,
    note_id: str,
    payload: EditNoteRequest,
    victim: UserProfile = Depends(require_victim),
):
    verify_victim_case_ownership(case_id, victim, action_label="EDIT_FOLLOWUP_NOTE")
    try:
        tracking = case_tracking_service.edit_follow_up_note(
            case_id=case_id,
            victim_id=victim.id,
            note_id=note_id,
            new_text=payload.note_text,
            category=payload.category,
            follow_up_date=payload.follow_up_date,
        )
        return ApiResponse(success=True, message="Follow-up note updated.", data=tracking)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/cases/{case_id}/notes/{note_id}", response_model=ApiResponse[CaseTrackingDetail])
def delete_follow_up_note(
    case_id: str,
    note_id: str,
    victim: UserProfile = Depends(require_victim),
):
    verify_victim_case_ownership(case_id, victim, action_label="DELETE_FOLLOWUP_NOTE")
    try:
        tracking = case_tracking_service.delete_follow_up_note(
            case_id=case_id,
            victim_id=victim.id,
            note_id=note_id,
        )
        return ApiResponse(success=True, message="Follow-up note deleted.", data=tracking)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.put("/cases/{case_id}/checklist/{item_id}", response_model=ApiResponse[CaseTrackingDetail])
@router.post("/cases/{case_id}/checklist/{item_id}/toggle", response_model=ApiResponse[CaseTrackingDetail])
def toggle_checklist_item(
    case_id: str,
    item_id: str,
    payload: ToggleChecklistItemRequest,
    victim: UserProfile = Depends(require_victim),
):
    """Marks an action checklist item as completed or incomplete in strict guided order."""
    verify_victim_case_ownership(case_id, victim, action_label="TOGGLE_CHECKLIST_ITEM")
    try:
        tracking = case_tracking_service.toggle_checklist_item(
            case_id=case_id,
            victim_id=victim.id,
            item_id=item_id,
            is_completed=payload.is_completed,
            current_user=victim,
        )
        return ApiResponse(
            success=True,
            message="Checklist item updated.",
            data=tracking,
        )
    except ChecklistOrderError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/cases/{case_id}/bank-email-draft", response_model=ApiResponse[BankEmailDraft])
def get_bank_email_draft(
    case_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """R2: Drafts a structured Bank Fraud Alert & Lien Request email for owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="VIEW_BANK_EMAIL_DRAFT")
    draft = case_tracking_service.generate_bank_email_draft(case_id, victim.id, current_user=victim)
    return ApiResponse(
        success=True,
        message=f"Bank fraud alert email drafted for {draft.victim_bank}.",
        data=draft,
    )


@router.post(
    "/cases/{case_id}/bank-email-draft/send",
    response_model=ApiResponse[Any],
    dependencies=[Depends(rate_limit("case_write", "RATE_LIMIT_WRITE_MAX", 60))],
)
def send_or_confirm_bank_email(
    case_id: str,
    payload: SendBankEmailRequest = Body(default=SendBankEmailRequest()),
    victim: UserProfile = Depends(require_victim),
):
    """R2: Dispatches or confirms the drafted bank fraud alert email on owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="SEND_BANK_EMAIL")
    try:
        result = case_tracking_service.send_or_confirm_bank_email(
            case_id=case_id,
            victim_id=victim.id,
            payload=payload,
            current_user=victim,
        )
        audit_service.record_event(
            actor_user_id=victim.id,
            actor_role=victim.role.value,
            action="BANK_ALERT_DISPATCHED",
            resource_type="case_tracking",
            resource_id=case_id,
            result="SUCCESS",
        )
        return ApiResponse(
            success=True,
            message=result["delivery_message"],
            data=result,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/cases/{case_id}/reminders", response_model=ApiResponse[ReminderSummaryResponse])
def get_case_reminders(
    case_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """R2: Evaluates live 30-minute SLA status for the owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="VIEW_CASE_REMINDERS")
    summary = case_tracking_service.check_and_dispatch_reminders(case_id, victim.id, current_user=victim)
    return ApiResponse(
        success=True,
        message="Step SLA and reminder status retrieved.",
        data=summary,
    )


@router.post("/cases/{case_id}/reminders/check", response_model=ApiResponse[ReminderSummaryResponse])
def run_reminder_check(
    case_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """R2: Triggers an immediate 30-minute overdue check for the owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="RUN_REMINDER_CHECK")
    summary = case_tracking_service.check_and_dispatch_reminders(case_id, victim.id, current_user=victim)
    return ApiResponse(
        success=True,
        message=f"SLA check complete. {summary.newly_dispatched_count} new reminder(s) dispatched.",
        data=summary,
    )


@router.post("/cases/{case_id}/reminders/{reminder_id}/acknowledge", response_model=ApiResponse[ReminderNotification])
def acknowledge_case_reminder(
    case_id: str,
    reminder_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Marks a 30-minute overdue reminder alert as acknowledged by the owning victim."""
    verify_victim_case_ownership(case_id, victim, action_label="ACKNOWLEDGE_REMINDER")
    try:
        rem = reminder_service.acknowledge_reminder(case_id, reminder_id)
        return ApiResponse(
            success=True,
            message="Reminder acknowledged.",
            data=rem,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/cases/{case_id}/reminders/demo-advance-clock", response_model=ApiResponse[ReminderSummaryResponse])
def demo_advance_reminder_clock(
    case_id: str,
    payload: DemoAdvanceClockRequest = Body(default=DemoAdvanceClockRequest()),
    victim: UserProfile = Depends(require_victim),
):
    """Shifts active step start time backward for SLA demo strictly on owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="ADVANCE_REMINDER_CLOCK")
    try:
        summary = case_tracking_service.demo_advance_step_clock(
            case_id=case_id,
            victim_id=victim.id,
            minutes=payload.minutes,
            current_user=victim,
        )
        return ApiResponse(
            success=True,
            message=f"Simulated {payload.minutes}m elapsed; {summary.newly_dispatched_count} reminder(s) dispatched.",
            data=summary,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/official-links", response_model=ApiResponse[List[OfficialLinkItem]])
def get_official_reporting_links():
    """Returns verified official reporting links (non-sensitive public directory)."""
    return ApiResponse(
        success=True,
        message="Official reporting links retrieved.",
        data=DEFAULT_OFFICIAL_LINKS,
    )
