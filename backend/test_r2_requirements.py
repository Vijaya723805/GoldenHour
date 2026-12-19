"""
GoldenHour Phase-2 R2 Verification Suite: Guided Actions and Bank Alerts
Verifies all 4 R2 'Done when' checks end-to-end against FastAPI tracking endpoints & services:
  1. Guided checklist covers Call 1930, Inform bank, Preserve evidence, File on portal
     and enforces strict sequential step order (HTTPException 400 on out-of-order skip).
  2. Bank alert email is drafted with all transaction details and mailto link.
  3. Each step is ticked off with completion timestamp and elapsed seconds recorded.
  4. 30-minute overdue reminders automatically dispatch and persist when a step exceeds 30m.
"""

import sys
from pathlib import Path

from fastapi import HTTPException

backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from main import app
from app.api.v1.endpoints.tracking import (
    get_case_tracking_detail,
    toggle_checklist_item,
    get_bank_email_draft,
    send_or_confirm_bank_email,
    get_case_reminders,
    demo_advance_reminder_clock,
    acknowledge_case_reminder,
)
from app.schemas.case_tracking import (
    ToggleChecklistItemRequest,
    SendBankEmailRequest,
    DemoAdvanceClockRequest,
)
from app.schemas.dashboard import CreateCaseRequest
from app.services.dashboard_service import dashboard_service
from app.services.case_tracking_service import case_tracking_service
from app.services.reminder_service import reminder_service


def run_r2_tests():
    print("=" * 80)
    print("🛡️  GOLDENHOUR PHASE-2 R2 TEST SUITE: GUIDED ACTIONS & BANK ALERTS")
    print("=" * 80)

    # Verify FastAPI router exposes all R2 endpoints on main app
    route_paths = set(app.openapi()["paths"].keys())
    expected_paths = {
        "/api/v1/tracking/cases/{case_id}",
        "/api/v1/tracking/cases/{case_id}/checklist/{item_id}/toggle",
        "/api/v1/tracking/cases/{case_id}/bank-email-draft",
        "/api/v1/tracking/cases/{case_id}/bank-email-draft/send",
        "/api/v1/tracking/cases/{case_id}/reminders",
        "/api/v1/tracking/cases/{case_id}/reminders/check",
        "/api/v1/tracking/cases/{case_id}/reminders/{reminder_id}/acknowledge",
        "/api/v1/tracking/cases/{case_id}/reminders/demo-advance-clock",
    }
    missing_routes = expected_paths - route_paths
    assert not missing_routes, f"Missing R2 FastAPI routes: {missing_routes}"
    print(f"  ✓ Verified {len(expected_paths)} R2 FastAPI routes registered on app")

    # Create a clean fictional case for R2 end-to-end testing
    new_case = dashboard_service.create_case(
        "user_r2_demo",
        CreateCaseRequest(
            title="Unauthorized UPI Payment via Phishing Link",
            fraud_category="PHISHING_PAYMENT_LINK",
            fraud_description="Fake KYC update link debited Rs 18,750 via UPI.",
            amount_lost=18750.0,
            transaction_id_utr="512345678901",
            beneficiary_upi_id="scam.kyc99@okhdfcbank",
            beneficiary_bank="HDFC Bank",
            contact_phone="+919876509876",
            contact_email="r2.victim@example.com",
        ),
    )
    case_id = new_case.id
    print(f"\n[SETUP] Created fresh R2 test case: {new_case.case_number} (ID: {case_id})")

    try:
        # -------------------------------------------------------------------------
        # CHECK 1: Guided Checklist (Call 1930, Inform Bank, Preserve Evidence, File on Portal)
        #          and strict right-order enforcement
        # -------------------------------------------------------------------------
        print("\n[CHECK 1] Verifying guided checklist content & strict sequential ordering...")
        resp = get_case_tracking_detail(case_id=case_id, authorization=None)
        assert resp.success is True
        tracking = resp.data
        items = tracking.checklist_items
        assert len(items) == 12

        core_keys = {it.core_action_key for it in items}
        for required_key in ("CALL_1930", "INFORM_BANK", "PRESERVE_EVIDENCE", "FILE_PORTAL"):
            assert required_key in core_keys, f"Missing required R2 core action: {required_key}"

        # Verify Step 1 is unlocked and Step 2+ are locked
        assert items[0].step_order == 1 and items[0].is_locked is False
        assert items[1].step_order == 2 and items[1].is_locked is True

        # Attempt to skip Step 1 and complete Step 2 -> must fail with HTTP 400
        try:
            toggle_checklist_item(
                case_id=case_id,
                item_id=items[1].id,
                payload=ToggleChecklistItemRequest(is_completed=True),
                authorization=None,
            )
            raise AssertionError("Expected HTTPException(400) when skipping Step 1")
        except HTTPException as exc:
            assert exc.status_code == 400, f"Expected HTTP 400, got {exc.status_code}"
            assert "Step 1" in str(exc.detail)
        print("  ✓ Required actions present & out-of-order skip blocked (HTTP 400)")

        # -------------------------------------------------------------------------
        # CHECK 2: Bank Alert Email Drafted with All Transaction Details
        # -------------------------------------------------------------------------
        print("\n[CHECK 2] Verifying drafted Bank Alert Email contains all transaction details...")
        email_resp = get_bank_email_draft(case_id=case_id, authorization=None)
        assert email_resp.success is True
        draft = email_resp.data
        assert draft.to_email, "Recipient bank email must be populated"
        assert "512345678901" in draft.subject and "512345678901" in draft.body
        assert "18,750.00" in draft.body
        assert "scam.kyc99@okhdfcbank" in draft.body
        assert "HDFC Bank" in draft.body
        assert draft.mailto_url.startswith("mailto:")
        assert len(draft.missing_fields) == 0, f"Expected zero missing fields, got {draft.missing_fields}"
        print(f"  ✓ Bank email drafted to {draft.to_email} (CC: {draft.cc_emails})")

        # -------------------------------------------------------------------------
        # CHECK 3: Each Step Ticked Off in Order with Timestamp & Elapsed Seconds Recorded
        # -------------------------------------------------------------------------
        print("\n[CHECK 3] Completing Step 1 (Call 1930) & Step 2 (Bank Email Alert) with timestamps...")
        step1_resp = toggle_checklist_item(
            case_id=case_id,
            item_id=items[0].id,
            payload=ToggleChecklistItemRequest(is_completed=True),
            authorization=None,
        )
        assert step1_resp.success is True
        t_after_1 = step1_resp.data
        assert t_after_1.checklist_items[0].is_completed is True
        assert t_after_1.checklist_items[0].completed_at is not None
        assert t_after_1.checklist_items[0].elapsed_seconds is not None
        assert t_after_1.checklist_items[1].is_locked is False
        print(
            f"  ✓ Step 1 completed at {t_after_1.checklist_items[0].completed_at} "
            f"({t_after_1.checklist_items[0].elapsed_seconds}s elapsed)"
        )

        # Confirm bank email sent -> records timestamp, logs timeline, auto-ticks Step 2
        send_resp = send_or_confirm_bank_email(
            case_id=case_id,
            payload=SendBankEmailRequest(send_via_smtp=False, auto_complete_bank_step=True),
            authorization=None,
        )
        assert send_resp.success is True
        send_data = send_resp.data
        assert send_data["draft"].email_sent_confirmed is True
        assert send_data["draft"].email_sent_at is not None
        t_after_2 = send_data["tracking"]
        assert t_after_2.checklist_items[1].is_completed is True
        assert t_after_2.checklist_items[1].completed_at is not None
        assert t_after_2.checklist_items[2].is_locked is False
        print(f"  ✓ Bank email confirmed & Step 2 auto-verified at {t_after_2.checklist_items[1].completed_at}")

        # -------------------------------------------------------------------------
        # CHECK 4: 30-Minute Overdue Reminders Go Out When Active Step Exceeds 30 Min
        # -------------------------------------------------------------------------
        print("\n[CHECK 4] Verifying 30-minute SLA reminder triggers when Step 3 is overdue...")
        sla_resp = demo_advance_reminder_clock(
            case_id=case_id,
            payload=DemoAdvanceClockRequest(minutes=31),
            authorization=None,
        )
        assert sla_resp.success is True
        sla_data = sla_resp.data
        assert sla_data.newly_dispatched_count == 1
        assert sla_data.active_step_sla.is_overdue is True
        assert sla_data.active_step_sla.active_step_order == 3
        assert len(sla_data.reminders) >= 1

        latest_rem = sla_data.reminders[0]
        assert latest_rem.step_order == 3
        assert latest_rem.minutes_overdue >= 1
        assert latest_rem.acknowledged is False
        print(
            f"  ✓ Reminder sent for Step {latest_rem.step_order} via {latest_rem.channel} "
            f"({latest_rem.minutes_overdue}m overdue)"
        )

        # Verify reminders endpoint reflects persisted reminder & unacknowledged count
        rem_summary = get_case_reminders(case_id=case_id, authorization=None).data
        assert rem_summary.unacknowledged_count >= 1

        # Acknowledge reminder
        ack_resp = acknowledge_case_reminder(
            case_id=case_id,
            reminder_id=latest_rem.id,
            authorization=None,
        )
        assert ack_resp.success is True
        assert ack_resp.data.acknowledged is True
        print("  ✓ Reminder acknowledgment persisted")

        # Verify Step 3 timeline has REMINDER_SENT and BANK_EMAIL_SENT events
        track_final = get_case_tracking_detail(case_id=case_id, authorization=None).data
        event_types = [ev.event_type for ev in track_final.timeline]
        assert "REMINDER_SENT" in event_types
        assert "BANK_EMAIL_SENT" in event_types
        print("  ✓ Timeline audit trail verified (REMINDER_SENT & BANK_EMAIL_SENT recorded)")
    finally:
        # Clean up temporary synthetic case so demo stores stay clean
        dashboard_service._cases.pop(case_id, None)
        dashboard_service._evidence.pop(case_id, None)
        dashboard_service._save_to_disk()
        case_tracking_service._tracking_store.pop(case_id, None)
        case_tracking_service._save_to_disk()
        reminder_service._reminders_by_case.pop(case_id, None)
        reminder_service._save_to_disk()

    print("\n" + "=" * 80)
    print("🎉 ALL 4 PHASE-2 R2 CHECKS PASSED END-TO-END!")
    print("=" * 80)


if __name__ == "__main__":
    run_r2_tests()
