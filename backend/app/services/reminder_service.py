import json
import smtplib
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import httpx

from app.core.config import settings
from app.schemas.case_tracking import ReminderNotification, TimelineEvent

REMINDERS_STORE_FILE = (
    Path(__file__).resolve().parent.parent.parent / "uploads" / "reminders_store.json"
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.astimezone(timezone.utc)
    return dt.astimezone(timezone.utc)


class ReminderService:
    """
    Monitors active guided checklist steps against the 30-minute SLA deadline
    and dispatches reminders via persistent In-App Alert, optional SMTP Email,
    and optional Webhook.
    """

    def __init__(self):
        # case_id -> list[ReminderNotification]
        self._reminders_by_case: Dict[str, List[ReminderNotification]] = {}
        self._load_from_disk()

    def _save_to_disk(self):
        try:
            REMINDERS_STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
            serialized: Dict[str, List[dict]] = {}
            for cid, items in self._reminders_by_case.items():
                serialized[cid] = [
                    it.dict() if hasattr(it, "dict") else it.model_dump()
                    for it in items
                ]
            with open(REMINDERS_STORE_FILE, "w", encoding="utf-8") as f:
                json.dump(serialized, f, default=str, indent=2)
        except Exception as e:
            print(f"[ReminderService] Could not persist reminders: {e}")

    def _load_from_disk(self):
        try:
            if REMINDERS_STORE_FILE.exists():
                with open(REMINDERS_STORE_FILE, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                for cid, items in raw.items():
                    loaded: List[ReminderNotification] = []
                    for it in items:
                        for dt_field in ("due_at", "sent_at", "acknowledged_at"):
                            if isinstance(it.get(dt_field), str):
                                it[dt_field] = _ensure_utc(datetime.fromisoformat(it[dt_field].replace("Z", "+00:00")))
                        loaded.append(ReminderNotification(**it))
                    self._reminders_by_case[cid] = loaded
        except Exception as e:
            print(f"[ReminderService] Could not load reminders: {e}")

    def is_smtp_configured(self) -> bool:
        return bool(
            settings.SMTP_HOST
            and settings.SMTP_USER
            and settings.SMTP_PASSWORD
        )

    def send_smtp_email(
        self,
        to_email: str,
        subject: str,
        body: str,
        cc_emails: Optional[List[str]] = None,
    ) -> Tuple[bool, str]:
        """Sends a real email over SMTP when SMTP credentials are configured in .env."""
        if not self.is_smtp_configured():
            return False, "SMTP credentials not configured in backend/.env"

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.SMTP_FROM_EMAIL or settings.SMTP_USER
        msg["To"] = to_email
        if cc_emails:
            msg["Cc"] = ", ".join(cc_emails)
        msg.set_content(body)

        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
                server.starttls()
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(msg)
            return True, f"Email delivered via SMTP ({settings.SMTP_HOST})"
        except Exception as exc:
            return False, f"SMTP error: {exc}"

    def _send_webhook(self, payload: dict) -> bool:
        if not settings.REMINDER_WEBHOOK_URL:
            return False
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.post(settings.REMINDER_WEBHOOK_URL, json=payload)
                return 200 <= resp.status_code < 300
        except Exception as exc:
            print(f"[ReminderService] Webhook delivery error: {exc}")
            return False

    def get_case_reminders(self, case_id: str) -> List[ReminderNotification]:
        return list(self._reminders_by_case.get(case_id, []))

    def acknowledge_reminder(
        self, case_id: str, reminder_id: str
    ) -> ReminderNotification:
        items = self._reminders_by_case.get(case_id, [])
        for rem in items:
            if rem.id == reminder_id:
                rem.acknowledged = True
                rem.acknowledged_at = _utcnow()
                self._save_to_disk()
                return rem
        raise ValueError(f"Reminder '{reminder_id}' not found for case '{case_id}'.")

    def evaluate_case_reminders(
        self,
        tracking,
        recipient_email: str,
        recipient_phone: Optional[str] = None,
        sla_minutes: Optional[int] = None,
    ) -> List[ReminderNotification]:
        """
        Checks incomplete steps in `tracking`. If any active/incomplete step has
        exceeded `due_at` (30 minutes from started_at) and has not yet had a reminder
        dispatched, creates and persists a ReminderNotification and logs to timeline.
        """
        now = _utcnow()
        sla_mins = sla_minutes or settings.STEP_REMINDER_MINUTES
        newly_sent: List[ReminderNotification] = []

        ordered_items = sorted(tracking.checklist_items, key=lambda x: x.step_order)
        for item in ordered_items:
            if item.is_completed:
                continue

            # Only evaluate steps that have actually started (the active step and any unlocked step)
            started_at = _ensure_utc(item.started_at)
            if started_at is None:
                continue
            item.started_at = started_at

            due_at = _ensure_utc(item.due_at) or (started_at + timedelta(minutes=sla_mins))
            item.due_at = due_at

            if now >= due_at and not item.reminder_sent:
                overdue_seconds = int((now - due_at).total_seconds())
                minutes_overdue = max(1, overdue_seconds // 60) if overdue_seconds >= 60 else 0
                elapsed_total_mins = max(sla_mins, int((now - started_at).total_seconds() // 60))

                subject = (
                    f"[GoldenHour Urgent Reminder] Step {item.step_order} overdue ({elapsed_total_mins}m elapsed) "
                    f"for Case {tracking.case_number}"
                )
                message = (
                    f"30-Minute SLA Alert: Step {item.step_order} ('{item.title}') has not been completed "
                    f"within {sla_mins} minutes ({elapsed_total_mins} min elapsed). "
                    f"Complete this step immediately to protect Golden Hour recovery."
                )

                channel = "IN_APP_ALERT"
                status = "DELIVERED"

                # Attempt real SMTP delivery if configured
                if self.is_smtp_configured() and recipient_email:
                    ok, _ = self.send_smtp_email(
                        to_email=recipient_email,
                        subject=subject,
                        body=(
                            f"{message}\n\n"
                            f"Case Number: {tracking.case_number}\n"
                            f"UTR: {tracking.transaction_id_utr or 'Pending'}\n"
                            f"Amount: INR {tracking.amount_lost:,.2f}\n"
                            f"Recommended Action: Open GoldenHour Emergency & Tracking console."
                        ),
                    )
                    if ok:
                        channel = "SMTP_EMAIL"

                # Attempt optional webhook dispatch
                if settings.REMINDER_WEBHOOK_URL:
                    hook_ok = self._send_webhook(
                        {
                            "case_id": tracking.case_id,
                            "case_number": tracking.case_number,
                            "step_id": item.id,
                            "step_order": item.step_order,
                            "step_title": item.title,
                            "minutes_overdue": minutes_overdue,
                            "due_at": due_at.isoformat(),
                            "sent_at": now.isoformat(),
                            "message": message,
                        }
                    )
                    if hook_ok and channel == "IN_APP_ALERT":
                        channel = "WEBHOOK"

                rem = ReminderNotification(
                    id=str(uuid.uuid4()),
                    case_id=tracking.case_id,
                    case_number=tracking.case_number,
                    step_id=item.id,
                    step_order=item.step_order,
                    step_title=item.title,
                    recipient_email=recipient_email,
                    recipient_phone=recipient_phone,
                    channel=channel,
                    status=status,
                    due_at=due_at,
                    sent_at=now,
                    minutes_overdue=minutes_overdue,
                    message=message,
                    acknowledged=False,
                )

                self._reminders_by_case.setdefault(tracking.case_id, []).insert(0, rem)
                item.reminder_sent = True
                item.reminder_sent_at = now
                item.is_overdue = True

                tracking.timeline.insert(
                    0,
                    TimelineEvent(
                        id=str(uuid.uuid4()),
                        title=f"30-Min Overdue Reminder Sent (Step {item.step_order})",
                        description=f"[{channel}] {message}",
                        event_type="REMINDER_SENT",
                        timestamp=now,
                        reference_id=rem.id,
                        badge_variant="crimson",
                    ),
                )
                newly_sent.append(rem)

            # Stop after the first incomplete (active) step since future steps are locked in order
            break

        if newly_sent:
            self._save_to_disk()

        return newly_sent


reminder_service = ReminderService()
