from typing import Optional, List, Any
from fastapi import APIRouter, Header, HTTPException, status, Body

from app.schemas.common import ApiResponse
from app.schemas.case_tracking import (
    CaseTrackingDetail,
    EmergencyDashboardData,
    OfficialLinkItem,
    AddNoteRequest,
    EditNoteRequest,
    UpdateReferenceNumbersRequest,
    UpdateTrackingStatusRequest,
    UpdateComplaintStatusRequest,
    ComplaintStatus,
    ToggleChecklistItemRequest,
    BankEmailDraft,
    SendBankEmailRequest,
    ReminderSummaryResponse,
    ReminderNotification,
    DemoAdvanceClockRequest
)
from app.services.case_tracking_service import (
    case_tracking_service,
    DEFAULT_OFFICIAL_LINKS,
    ChecklistOrderError
)
from app.services.reminder_service import reminder_service
from app.services.auth_service import auth_service
from app.services.dashboard_service import dashboard_service

router = APIRouter()


def extract_token(auth_header: Any = None) -> str:
    if isinstance(auth_header, str):
        return auth_header.replace("Bearer ", "").strip()
    return ""


@router.get("/cases/{case_id}", response_model=ApiResponse[CaseTrackingDetail])
def get_case_tracking_detail(case_id: str, authorization: Optional[str] = Header(None)):
    """
    Module 7: Emergency Response and Case Tracking.
    Retrieves complete tracking details, emergency checklist (10 min, 1 hr, 24 hr),
    case timeline, manual reference numbers, follow-up notes, and documents.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    tracking = case_tracking_service.get_case_tracking(case_id, victim_id, current_user=user)
    return ApiResponse(
        success=True,
        message=f"Tracking details loaded for case '{tracking.case_number}'.",
        data=tracking
    )


@router.get("/cases/{case_id}/dashboard", response_model=ApiResponse[EmergencyDashboardData])
def get_emergency_dashboard(case_id: str, authorization: Optional[str] = Header(None)):
    """
    Module 7: Emergency Dashboard.
    Provides real-time case status, prioritized next actions, pending checklist items,
    ready download documents, follow-up details, and verified official links.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    data = case_tracking_service.get_emergency_dashboard(case_id, victim_id, current_user=user)
    return ApiResponse(
        success=True,
        message="Emergency dashboard data loaded.",
        data=data
    )


@router.put("/cases/{case_id}/reference-numbers", response_model=ApiResponse[CaseTrackingDetail])
def update_reference_numbers(
    case_id: str,
    payload: UpdateReferenceNumbersRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Allows citizens to manually log official complaint reference numbers:
    - 1930 NCRP Acknowledgement Token
    - Bank Dispute Service Request (SR) number
    - Police station GD / FIR reference
    Strictly records confirmation only when entered by complainant.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    tracking = case_tracking_service.update_reference_numbers(
        case_id=case_id,
        victim_id=victim_id,
        ncrp_token=payload.ncrp_token,
        bank_sr_number=payload.bank_sr_number,
        police_ref=payload.police_ref,
        confirm_ncrp_submitted=payload.confirm_ncrp_submitted,
        confirm_bank_submitted=payload.confirm_bank_submitted
    )
    return ApiResponse(
        success=True,
        message="Official complaint reference numbers saved.",
        data=tracking
    )


@router.put("/cases/{case_id}/status", response_model=ApiResponse[CaseTrackingDetail])
def update_case_status(
    case_id: str,
    payload: UpdateTrackingStatusRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Updates citizen follow-up status (e.g. REPORTED_TO_1930, BANK_DISPUTE_SUBMITTED,
    UNDER_BANK_INVESTIGATION, LIEN_INQUIRY_ACTIVE, RESOLVED) and creates a timeline event.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    tracking = case_tracking_service.update_tracking_status(
        case_id=case_id,
        victim_id=victim_id,
        new_status=payload.status,
        note=payload.status_change_note
    )
    return ApiResponse(
        success=True,
        message=f"Case status updated to '{payload.status.value}'.",
        data=tracking
    )


@router.put("/cases/{case_id}/complaint-status", response_model=ApiResponse[CaseTrackingDetail])
def update_complaint_status_endpoint(
    case_id: str,
    payload: UpdateComplaintStatusRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Manually updates formal complaint status (ONLY triggered by explicit citizen action).
    Preserves audit history of all status transitions.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    tracking = case_tracking_service.update_complaint_status(
        case_id=case_id,
        victim_id=victim_id,
        status=payload.status,
        note=payload.note
    )
    return ApiResponse(
        success=True,
        message=f"Complaint status successfully updated to '{payload.status.value}'.",
        data=tracking
    )


@router.post("/cases/{case_id}/notes", response_model=ApiResponse[CaseTrackingDetail])
def add_follow_up_note(
    case_id: str,
    payload: AddNoteRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Adds a follow-up note to the case (e.g., summary of bank phone call or branch visit).
    Chronologically archives note and updates action timeline.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    tracking = case_tracking_service.add_follow_up_note(
        case_id=case_id,
        victim_id=victim_id,
        note_text=payload.note_text,
        category=payload.category or "General Follow-up",
        follow_up_date=payload.follow_up_date
    )
    return ApiResponse(
        success=True,
        message="Follow-up note logged successfully.",
        data=tracking
    )


@router.put("/cases/{case_id}/notes/{note_id}", response_model=ApiResponse[CaseTrackingDetail])
def edit_follow_up_note(
    case_id: str,
    note_id: str,
    payload: EditNoteRequest,
    authorization: Optional[str] = Header(None)
):
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    try:
        tracking = case_tracking_service.edit_follow_up_note(
            case_id=case_id,
            victim_id=victim_id,
            note_id=note_id,
            new_text=payload.note_text,
            category=payload.category,
            follow_up_date=payload.follow_up_date
        )
        return ApiResponse(success=True, message="Follow-up note updated.", data=tracking)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/cases/{case_id}/notes/{note_id}", response_model=ApiResponse[CaseTrackingDetail])
def delete_follow_up_note(
    case_id: str,
    note_id: str,
    authorization: Optional[str] = Header(None)
):
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    try:
        tracking = case_tracking_service.delete_follow_up_note(
            case_id=case_id,
            victim_id=victim_id,
            note_id=note_id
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
    authorization: Optional[str] = Header(None)
):
    """
    Marks an action checklist item as completed or incomplete in strict guided order.
    Records completion timestamp and elapsed duration, and logs a timeline event.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    try:
        tracking = case_tracking_service.toggle_checklist_item(
            case_id=case_id,
            victim_id=victim_id,
            item_id=item_id,
            is_completed=payload.is_completed,
            current_user=user
        )
        return ApiResponse(
            success=True,
            message="Checklist item updated.",
            data=tracking
        )
    except ChecklistOrderError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/cases/{case_id}/bank-email-draft", response_model=ApiResponse[BankEmailDraft])
def get_bank_email_draft(case_id: str, authorization: Optional[str] = Header(None)):
    """
    R2: Drafts a structured Bank Fraud Alert & Lien Request email pre-filled with
    all extracted/verified transaction details and victim contact info.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    draft = case_tracking_service.generate_bank_email_draft(case_id, victim_id, current_user=user)
    return ApiResponse(
        success=True,
        message=f"Bank fraud alert email drafted for {draft.victim_bank}.",
        data=draft
    )


@router.post("/cases/{case_id}/bank-email-draft/send", response_model=ApiResponse[Any])
def send_or_confirm_bank_email(
    case_id: str,
    payload: SendBankEmailRequest = Body(default=SendBankEmailRequest()),
    authorization: Optional[str] = Header(None),
):
    """
    R2: Dispatches the drafted bank fraud alert email (via SMTP if configured, or
    confirms mailto/client dispatch), records exact timestamp, and updates checklist.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    try:
        result = case_tracking_service.send_or_confirm_bank_email(
            case_id=case_id,
            victim_id=victim_id,
            payload=payload,
            current_user=user,
        )
        return ApiResponse(
            success=True,
            message=result["delivery_message"],
            data=result,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/cases/{case_id}/reminders", response_model=ApiResponse[ReminderSummaryResponse])
def get_case_reminders(case_id: str, authorization: Optional[str] = Header(None)):
    """
    R2: Evaluates live 30-minute SLA status for the active step and returns
    dispatched reminder notifications.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    summary = case_tracking_service.check_and_dispatch_reminders(case_id, victim_id, current_user=user)
    return ApiResponse(
        success=True,
        message="Step SLA and reminder status retrieved.",
        data=summary,
    )


@router.post("/cases/{case_id}/reminders/check", response_model=ApiResponse[ReminderSummaryResponse])
def run_reminder_check(case_id: str, authorization: Optional[str] = Header(None)):
    """
    R2: Triggers an immediate 30-minute overdue check and dispatches any pending reminders.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    summary = case_tracking_service.check_and_dispatch_reminders(case_id, victim_id, current_user=user)
    return ApiResponse(
        success=True,
        message=f"SLA check complete. {summary.newly_dispatched_count} new reminder(s) dispatched.",
        data=summary,
    )


@router.post("/cases/{case_id}/reminders/{reminder_id}/acknowledge", response_model=ApiResponse[ReminderNotification])
def acknowledge_case_reminder(
    case_id: str,
    reminder_id: str,
    authorization: Optional[str] = Header(None),
):
    """Marks a 30-minute overdue reminder alert as acknowledged by the citizen."""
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
    authorization: Optional[str] = Header(None),
):
    """
    MC-2 Demo / QA helper: Shifts the active step start time backward by N minutes
    (default 31) so the real 30-minute SLA check detects overdue elapsed time and sends a reminder.
    """
    token = extract_token(authorization)
    user = auth_service.get_current_user(token)
    victim_id = user.id if user else "user_demo_772"

    try:
        summary = case_tracking_service.demo_advance_step_clock(
            case_id=case_id,
            victim_id=victim_id,
            minutes=payload.minutes,
            current_user=user,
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
    """
    Returns verified official reporting links:
    - National Cybercrime Reporting Portal: https://cybercrime.gov.in/
    - Cybercrime Helpline: 1930
    - Major Indian Bank cyber dispute desks
    """
    return ApiResponse(
        success=True,
        message="Official reporting links retrieved.",
        data=DEFAULT_OFFICIAL_LINKS
    )
