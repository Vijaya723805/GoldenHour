import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.db.supabase_client import db_manager
from app.schemas.assistance import (
    AssignedHelperSummary,
    AssistanceMessage,
    AssistanceProposal,
    AssistanceRequestDetail,
    AssistanceStatus,
    AuthorisedCaseView,
    CreateAssistanceRequest,
    HelperProposalRequest,
    SendAssistanceMessageRequest,
    SupportNoteItem,
    UpdateProgressRequest,
)
from app.schemas.auth import UserProfile, UserRole
from app.services.auth_service import auth_service
from app.services.dashboard_service import dashboard_service


class ConflictError(ValueError):
    """Raised when an atomic assignment fails because another helper already accepted the request."""
    pass


class ForbiddenAssistanceError(PermissionError):
    """Raised when a user attempts to access an assistance request or case they are not authorised for."""
    pass


class SupabaseStorageError(RuntimeError):
    """Raised when Supabase PostgreSQL is unavailable or required schema/RPC is not migrated."""
    pass


class AssistanceService:
    """
    Supabase PostgreSQL-backed Victim-Helper Assistance Service.
    All reads/writes go directly to Supabase; no local JSON persistence is used.
    """

    def _require_client(self):
        client = db_manager.admin_client
        if not (db_manager.is_connected and client):
            raise SupabaseStorageError(
                "Supabase PostgreSQL is not connected. Configure SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY."
            )
        return client

    @staticmethod
    def _wrap_db_error(exc: Exception, context: str) -> Exception:
        msg = str(exc)
        if "PGRST205" in msg or "PGRST202" in msg or "schema cache" in msg.lower():
            return SupabaseStorageError(
                f"Supabase schema migration incomplete ({context}): {msg}. "
                "Run `python scripts/migrate_supabase.py apply` in backend/ to apply pending supabase/migrations/."
            )
        if "ConnectError" in msg or "getaddrinfo" in msg or "ConnectionError" in msg:
            return SupabaseStorageError(f"Unable to reach Supabase PostgreSQL ({context}): {msg}")
        return exc

    @staticmethod
    def _parse_dt(val: Any) -> datetime:
        if isinstance(val, datetime):
            return val
        if isinstance(val, str) and val.strip():
            try:
                return datetime.fromisoformat(val.replace("Z", "+00:00"))
            except Exception:
                pass
        return datetime.now(timezone.utc)

    def _hydrate_requests(self, client, rows: List[Dict[str, Any]]) -> List[AssistanceRequestDetail]:
        if not rows:
            return []

        req_ids = [str(r["id"]) for r in rows]
        case_ids = list({str(r["case_id"]) for r in rows})
        user_ids = list(
            {str(r["victim_id"]) for r in rows}
            | {str(r["assigned_helper_id"]) for r in rows if r.get("assigned_helper_id")}
        )

        cases_map: Dict[str, Dict[str, Any]] = {}
        try:
            c_rows = (
                client.table("fraud_cases")
                .select("id,case_number,title,amount_lost,fraud_category")
                .in_("id", case_ids)
                .execute()
                .data
                or []
            )
            for c in c_rows:
                cases_map[str(c["id"])] = c
        except Exception as exc:
            raise self._wrap_db_error(exc, "fraud_cases lookup")

        profiles_map: Dict[str, Dict[str, Any]] = {}
        if user_ids:
            try:
                p_rows = (
                    client.table("profiles")
                    .select("id,full_name,email,helper_organization,helper_specialization")
                    .in_("id", user_ids)
                    .execute()
                    .data
                    or []
                )
                for p in p_rows:
                    profiles_map[str(p["id"])] = p
            except Exception:
                pass

        proposals_by_req: Dict[str, List[AssistanceProposal]] = {rid: [] for rid in req_ids}
        try:
            prop_rows = (
                client.table("assistance_proposals")
                .select("*")
                .in_("request_id", req_ids)
                .order("created_at", desc=False)
                .execute()
                .data
                or []
            )
            for p in prop_rows:
                hid = str(p["helper_id"])
                h_prof = profiles_map.get(hid) or {}
                h_name = h_prof.get("full_name")
                if not h_name:
                    u = auth_service.get_user_by_id(hid)
                    h_name = u.full_name if u else "Certified Helper"
                proposals_by_req[str(p["request_id"])].append(
                    AssistanceProposal(
                        id=str(p["id"]),
                        request_id=str(p["request_id"]),
                        case_id=str(p["case_id"]),
                        helper_id=hid,
                        helper_name=h_name,
                        proposed_actions=p.get("proposed_actions") or "",
                        guidance_notes=p.get("guidance_notes") or "",
                        estimated_timeline=p.get("estimated_timeline") or "Within 2 hours",
                        status=p.get("status") or "SUBMITTED",
                        created_at=self._parse_dt(p.get("created_at")),
                        updated_at=self._parse_dt(p.get("updated_at")),
                    )
                )
        except Exception as exc:
            raise self._wrap_db_error(exc, "assistance_proposals lookup")

        messages_by_req: Dict[str, List[AssistanceMessage]] = {rid: [] for rid in req_ids}
        try:
            msg_rows = (
                client.table("assistance_messages")
                .select("*")
                .in_("request_id", req_ids)
                .order("created_at", desc=False)
                .execute()
                .data
                or []
            )
            for m in msg_rows:
                messages_by_req[str(m["request_id"])].append(
                    AssistanceMessage(
                        id=str(m["id"]),
                        request_id=str(m["request_id"]),
                        sender_id=str(m["sender_id"]),
                        sender_role=m.get("sender_role") or "VICTIM",
                        sender_name=m.get("sender_name") or "User",
                        message_text=m.get("message_text") or "",
                        created_at=self._parse_dt(m.get("created_at")),
                    )
                )
        except Exception as exc:
            raise self._wrap_db_error(exc, "assistance_messages lookup")

        results: List[AssistanceRequestDetail] = []
        for r in rows:
            rid = str(r["id"])
            cid = str(r["case_id"])
            vid = str(r["victim_id"])
            hid = str(r["assigned_helper_id"]) if r.get("assigned_helper_id") else None

            c_info = cases_map.get(cid, {})
            v_info = profiles_map.get(vid, {})
            h_info = profiles_map.get(hid) if hid else None

            assigned_helper = None
            if hid:
                if h_info:
                    assigned_helper = AssignedHelperSummary(
                        id=hid,
                        full_name=h_info.get("full_name") or "Certified Helper",
                        email=h_info.get("email") or "",
                        helper_organization=h_info.get("helper_organization"),
                        helper_specialization=h_info.get("helper_specialization"),
                    )
                else:
                    h_prof = auth_service.get_user_by_id(hid)
                    if h_prof:
                        assigned_helper = AssignedHelperSummary(
                            id=h_prof.id,
                            full_name=h_prof.full_name,
                            email=h_prof.email,
                            helper_organization=h_prof.helper_organization,
                            helper_specialization=h_prof.helper_specialization,
                        )

            raw_notes = r.get("support_notes") or []
            support_notes = [SupportNoteItem(**n) for n in raw_notes if isinstance(n, dict)]

            results.append(
                AssistanceRequestDetail(
                    id=rid,
                    case_id=cid,
                    case_number=c_info.get("case_number") or cid,
                    case_title=c_info.get("title") or "Fraud Case",
                    amount_lost=float(c_info.get("amount_lost") or 0.0),
                    fraud_category=c_info.get("fraud_category") or "OTHER",
                    victim_id=vid,
                    victim_name=v_info.get("full_name") or "Citizen Complainant",
                    assigned_helper_id=hid,
                    assigned_helper=assigned_helper,
                    status=AssistanceStatus(r.get("status") or "PENDING"),
                    victim_message=r.get("victim_message") or "",
                    urgency_level=r.get("urgency_level") or "HIGH",
                    progress_summary=r.get("progress_summary"),
                    support_notes=support_notes,
                    proposals=proposals_by_req.get(rid, []),
                    messages=messages_by_req.get(rid, []),
                    rejected_by_helper_ids=[str(x) for x in (r.get("rejected_by_helper_ids") or [])],
                    accepted_at=self._parse_dt(r["accepted_at"]) if r.get("accepted_at") else None,
                    completed_at=self._parse_dt(r["completed_at"]) if r.get("completed_at") else None,
                    created_at=self._parse_dt(r.get("created_at")),
                    updated_at=self._parse_dt(r.get("updated_at")),
                )
            )
        return results

    def _fetch_single_request_row(self, client, request_id: str) -> Dict[str, Any]:
        try:
            res = (
                client.table("assistance_requests")
                .select("*")
                .eq("id", request_id)
                .limit(1)
                .execute()
            )
        except Exception as exc:
            raise self._wrap_db_error(exc, "assistance_requests fetch")
        if not res.data:
            raise ValueError("Assistance request not found.")
        return res.data[0]

    def _build_authorised_case_view(self, case_id: str, victim_id: str) -> Optional[AuthorisedCaseView]:
        case_detail = dashboard_service.get_case_detail(case_id, victim_id)
        if not case_detail:
            return None
        ev_items = []
        for ev in case_detail.evidence_items:
            ev_items.append({
                "id": ev.id,
                "file_name": ev.file_name,
                "category": ev.category.value if hasattr(ev.category, "value") else str(ev.category),
                "description": ev.description,
                "file_size_bytes": ev.file_size_bytes,
                "created_at": ev.created_at.isoformat() if hasattr(ev.created_at, "isoformat") else str(ev.created_at or ""),
            })
        return AuthorisedCaseView(
            id=case_detail.id,
            case_number=case_detail.case_number,
            title=case_detail.title,
            fraud_category=case_detail.fraud_category,
            fraud_description=case_detail.fraud_description,
            amount_lost=float(case_detail.amount_lost or 0.0),
            transaction_id_utr=case_detail.transaction_id_utr,
            beneficiary_upi_id=case_detail.beneficiary_upi_id,
            beneficiary_bank=case_detail.beneficiary_bank,
            app_used=case_detail.app_used,
            incident_date=case_detail.incident_date.isoformat() if hasattr(case_detail.incident_date, "isoformat") else str(case_detail.incident_date or ""),
            status=case_detail.status.value if hasattr(case_detail.status, "value") else str(case_detail.status),
            golden_hour_active=case_detail.golden_hour_active,
            evidence_count=case_detail.evidence_count,
            evidence_items=ev_items,
        )

    def create_request(self, victim: UserProfile, payload: CreateAssistanceRequest) -> AssistanceRequestDetail:
        client = self._require_client()
        case_detail = dashboard_service.get_case_detail(payload.case_id, victim.id)
        if not case_detail:
            raise ForbiddenAssistanceError("Fraud case not found or does not belong to you.")

        try:
            existing = (
                client.table("assistance_requests")
                .select("id,status")
                .eq("case_id", payload.case_id)
                .eq("victim_id", victim.id)
                .in_("status", ["PENDING", "ACCEPTED", "IN_PROGRESS"])
                .limit(1)
                .execute()
            )
            if existing.data:
                raise ConflictError(
                    f"An active assistance request ({existing.data[0]['status']}) already exists for this case."
                )

            now_iso = datetime.now(timezone.utc).isoformat()
            req_id = f"asst_{uuid.uuid4().hex[:10]}"
            row = {
                "id": req_id,
                "case_id": case_detail.id,
                "victim_id": victim.id,
                "assigned_helper_id": None,
                "status": AssistanceStatus.PENDING.value,
                "victim_message": payload.victim_message.strip(),
                "urgency_level": payload.urgency_level.upper(),
                "support_notes": [],
                "rejected_by_helper_ids": [],
                "created_at": now_iso,
                "updated_at": now_iso,
            }
            ins = client.table("assistance_requests").insert(row).execute()
            inserted_row = ins.data[0] if ins.data else row
            return self._hydrate_requests(client, [inserted_row])[0]
        except (ConflictError, ForbiddenAssistanceError):
            raise
        except Exception as exc:
            raise self._wrap_db_error(exc, "create assistance request")

    def list_victim_requests(self, victim_id: str, case_id: Optional[str] = None) -> List[AssistanceRequestDetail]:
        client = self._require_client()
        try:
            q = client.table("assistance_requests").select("*").eq("victim_id", victim_id)
            if case_id:
                q = q.eq("case_id", case_id)
            rows = q.order("updated_at", desc=True).execute().data or []
            return self._hydrate_requests(client, rows)
        except Exception as exc:
            raise self._wrap_db_error(exc, "list victim assistance requests")

    def list_helper_requests(self, helper: UserProfile) -> List[AssistanceRequestDetail]:
        """Returns ONLY PENDING requests (not rejected by this helper) and requests assigned to THIS helper."""
        client = self._require_client()
        try:
            rows = (
                client.table("assistance_requests")
                .select("*")
                .or_(f"status.eq.PENDING,assigned_helper_id.eq.{helper.id}")
                .order("updated_at", desc=True)
                .execute()
                .data
                or []
            )
            hydrated = self._hydrate_requests(client, rows)
            return [
                r
                for r in hydrated
                if r.assigned_helper_id == helper.id
                or (r.status == AssistanceStatus.PENDING and helper.id not in r.rejected_by_helper_ids)
            ]
        except Exception as exc:
            raise self._wrap_db_error(exc, "list helper assistance requests")

    def get_helper_overview(self, helper: UserProfile) -> Dict[str, Any]:
        reqs = self.list_helper_requests(helper)
        pending = sum(1 for r in reqs if r.status == AssistanceStatus.PENDING)
        accepted = sum(
            1 for r in reqs
            if r.assigned_helper_id == helper.id and r.status in (AssistanceStatus.ACCEPTED, AssistanceStatus.IN_PROGRESS)
        )
        completed = sum(
            1 for r in reqs
            if r.assigned_helper_id == helper.id and r.status == AssistanceStatus.COMPLETED
        )
        total_proposals = sum(
            sum(1 for p in r.proposals if p.helper_id == helper.id)
            for r in reqs
            if r.assigned_helper_id == helper.id
        )
        return {
            "pending_requests": pending,
            "accepted_requests": accepted,
            "completed_cases": completed,
            "total_proposals": total_proposals,
            "total_visible": len(reqs),
        }

    def get_helper_request_detail(self, request_id: str, helper: UserProfile) -> AssistanceRequestDetail:
        client = self._require_client()
        row = self._fetch_single_request_row(client, request_id)
        if row.get("status") != AssistanceStatus.PENDING.value and str(row.get("assigned_helper_id") or "") != helper.id:
            raise ForbiddenAssistanceError(
                "Access denied: this assistance request is assigned to another helper or not authorised for your review."
            )
        detail = self._hydrate_requests(client, [row])[0]
        detail.authorised_case = self._build_authorised_case_view(detail.case_id, detail.victim_id)
        return detail

    def get_helper_evidence_file(self, request_id: str, evidence_id: str, helper: UserProfile) -> tuple[bytes, str]:
        """Streams an evidence file ONLY if the helper is authorised on this request."""
        from app.services.storage_service import storage_service

        detail = self.get_helper_request_detail(request_id, helper)
        case_detail = dashboard_service.get_case_detail(detail.case_id, detail.victim_id)
        if not case_detail:
            raise ValueError("Authorised case not found.")
        target = next((ev for ev in (case_detail.evidence_items or []) if ev.id == evidence_id), None)
        if not target:
            raise ValueError("Evidence item not found on this case.")
        content = storage_service.get_file_content(target.storage_path)
        if not content:
            raise ValueError("Evidence file content is unavailable.")
        return content, (target.content_type or "application/octet-stream")

    def accept_request(
        self, request_id: str, helper: UserProfile, proposal_id: Optional[str] = None
    ) -> AssistanceRequestDetail:
        """
        Atomically assigns the request to `helper` via PostgreSQL RPC `accept_assistance_request`
        with row-level locking (`FOR UPDATE`). Prevents concurrent duplicate assignments.
        """
        client = self._require_client()
        # Keep public.profiles role/helper_status in sync before SQL RPC check
        auth_service.sync_profile_role_columns(helper)
        try:
            rpc_res = client.rpc(
                "accept_assistance_request",
                {
                    "p_request_id": request_id,
                    "p_helper_id": helper.id,
                    "p_proposal_id": proposal_id,
                },
            ).execute()
        except Exception as exc:
            msg = str(exc)
            if "23505" in msg or "Conflict:" in msg or "already" in msg.lower():
                raise ConflictError("Request already accepted by another helper and cannot be claimed again.")
            if "P0002" in msg or "not found" in msg.lower():
                raise ValueError("Assistance request not found.")
            if "42501" in msg or "Forbidden" in msg or "Unauthorized" in msg:
                raise ForbiddenAssistanceError(msg)
            raise self._wrap_db_error(exc, "accept_assistance_request RPC")

        if not rpc_res.data:
            raise ConflictError("Request already accepted by another helper.")

        now_iso = datetime.now(timezone.utc).isoformat()
        try:
            row = self._fetch_single_request_row(client, request_id)
            notes = list(row.get("support_notes") or [])
            notes.append({
                "id": f"note_{uuid.uuid4().hex[:8]}",
                "author_id": helper.id,
                "author_name": helper.full_name,
                "note_text": f"Assistance request accepted by {helper.full_name}. Initial case review started.",
                "created_at": now_iso,
            })
            client.table("assistance_requests").update({
                "progress_summary": f"Accepted by {helper.full_name}. Initial case review started.",
                "support_notes": notes,
                "updated_at": now_iso,
            }).eq("id", request_id).eq("assigned_helper_id", helper.id).execute()
        except Exception:
            pass

        return self.get_helper_request_detail(request_id, helper)

    def reject_request(self, request_id: str, helper: UserProfile, reason: str = "") -> AssistanceRequestDetail:
        client = self._require_client()
        row = self._fetch_single_request_row(client, request_id)
        current_status = row.get("status")
        assigned_id = str(row.get("assigned_helper_id") or "")

        if current_status != AssistanceStatus.PENDING.value:
            if assigned_id and assigned_id != helper.id:
                raise ForbiddenAssistanceError("You are not authorised to reject a request assigned to another helper.")
            raise ConflictError(f"Cannot decline request in {current_status} status.")

        rejected_ids = [str(x) for x in (row.get("rejected_by_helper_ids") or [])]
        if helper.id not in rejected_ids:
            rejected_ids.append(helper.id)

        now_iso = datetime.now(timezone.utc).isoformat()
        summary = reason.strip() or f"Declined by {helper.full_name}."
        notes = list(row.get("support_notes") or [])
        notes.append({
            "id": f"note_{uuid.uuid4().hex[:8]}",
            "author_id": helper.id,
            "author_name": helper.full_name,
            "note_text": f"Request declined by {helper.full_name}." + (f" Reason: {reason.strip()}" if reason.strip() else ""),
            "created_at": now_iso,
        })

        try:
            upd = (
                client.table("assistance_requests")
                .update({
                    "status": AssistanceStatus.REJECTED.value,
                    "rejected_by_helper_ids": rejected_ids,
                    "progress_summary": summary,
                    "support_notes": notes,
                    "updated_at": now_iso,
                })
                .eq("id", request_id)
                .eq("status", AssistanceStatus.PENDING.value)
                .execute()
            )
            if not upd.data:
                raise ConflictError("Request status changed before decline could be saved.")
            return self._hydrate_requests(client, upd.data)[0]
        except ConflictError:
            raise
        except Exception as exc:
            raise self._wrap_db_error(exc, "reject assistance request")

    def submit_proposal(
        self, request_id: str, helper: UserProfile, payload: HelperProposalRequest
    ) -> AssistanceRequestDetail:
        client = self._require_client()
        row = self._fetch_single_request_row(client, request_id)
        if str(row.get("assigned_helper_id") or "") != helper.id:
            raise ForbiddenAssistanceError("Accept and be assigned to this request before submitting a proposal.")

        now_iso = datetime.now(timezone.utc).isoformat()
        prop_row = {
            "id": f"prop_{uuid.uuid4().hex[:10]}",
            "request_id": request_id,
            "case_id": str(row["case_id"]),
            "helper_id": helper.id,
            "proposed_actions": payload.proposed_actions.strip(),
            "guidance_notes": payload.guidance_notes.strip(),
            "estimated_timeline": payload.estimated_timeline.strip(),
            "status": "SUBMITTED",
            "created_at": now_iso,
            "updated_at": now_iso,
        }
        notes = list(row.get("support_notes") or [])
        notes.append({
            "id": f"note_{uuid.uuid4().hex[:8]}",
            "author_id": helper.id,
            "author_name": helper.full_name,
            "note_text": f"Action proposal submitted ({payload.estimated_timeline.strip()}).",
            "created_at": now_iso,
        })
        try:
            client.table("assistance_proposals").insert(prop_row).execute()
            new_status = (
                AssistanceStatus.IN_PROGRESS.value
                if row.get("status") == AssistanceStatus.ACCEPTED.value
                else row.get("status")
            )
            client.table("assistance_requests").update({
                "status": new_status,
                "progress_summary": f"Action proposal submitted by {helper.full_name}.",
                "support_notes": notes,
                "updated_at": now_iso,
            }).eq("id", request_id).execute()
        except Exception as exc:
            raise self._wrap_db_error(exc, "submit proposal")

        return self.get_helper_request_detail(request_id, helper)

    def update_progress(
        self, request_id: str, helper: UserProfile, payload: UpdateProgressRequest
    ) -> AssistanceRequestDetail:
        client = self._require_client()
        row = self._fetch_single_request_row(client, request_id)
        if str(row.get("assigned_helper_id") or "") != helper.id:
            raise ForbiddenAssistanceError("Only the assigned helper can update progress.")

        now_iso = datetime.now(timezone.utc).isoformat()
        notes = list(row.get("support_notes") or [])
        if payload.support_note and payload.support_note.strip():
            notes.append({
                "id": f"note_{uuid.uuid4().hex[:8]}",
                "author_id": helper.id,
                "author_name": helper.full_name,
                "note_text": payload.support_note.strip(),
                "created_at": now_iso,
            })

        update_fields: Dict[str, Any] = {
            "status": payload.status.value,
            "support_notes": notes,
            "updated_at": now_iso,
        }
        if payload.progress_summary:
            update_fields["progress_summary"] = payload.progress_summary.strip()
        if payload.status == AssistanceStatus.COMPLETED:
            update_fields["completed_at"] = now_iso

        try:
            client.table("assistance_requests").update(update_fields).eq("id", request_id).execute()
        except Exception as exc:
            raise self._wrap_db_error(exc, "update assistance progress")

        return self.get_helper_request_detail(request_id, helper)

    def send_message(
        self, request_id: str, sender: UserProfile, payload: SendAssistanceMessageRequest
    ) -> AssistanceRequestDetail:
        client = self._require_client()
        row = self._fetch_single_request_row(client, request_id)

        is_victim = sender.role == UserRole.VICTIM and str(row.get("victim_id")) == sender.id
        is_assigned_helper = sender.role == UserRole.HELPER and str(row.get("assigned_helper_id") or "") == sender.id
        if not (is_victim or is_assigned_helper):
            raise ForbiddenAssistanceError("Only the victim and assigned helper can message on this request.")

        now_iso = datetime.now(timezone.utc).isoformat()
        msg_row = {
            "id": f"msg_{uuid.uuid4().hex[:10]}",
            "request_id": request_id,
            "sender_id": sender.id,
            "sender_role": sender.role.value,
            "sender_name": sender.full_name,
            "message_text": payload.message_text.strip(),
            "created_at": now_iso,
        }
        try:
            client.table("assistance_messages").insert(msg_row).execute()
            client.table("assistance_requests").update({"updated_at": now_iso}).eq("id", request_id).execute()
            updated_row = self._fetch_single_request_row(client, request_id)
            return self._hydrate_requests(client, [updated_row])[0]
        except Exception as exc:
            raise self._wrap_db_error(exc, "send assistance message")

    def list_all_requests_for_admin(self) -> List[AssistanceRequestDetail]:
        client = self._require_client()
        try:
            rows = (
                client.table("assistance_requests")
                .select("*")
                .order("updated_at", desc=True)
                .execute()
                .data
                or []
            )
            return self._hydrate_requests(client, rows)
        except Exception as exc:
            raise self._wrap_db_error(exc, "admin list assistance requests")

    def get_admin_assistance_stats(self) -> Dict[str, Any]:
        reqs = self.list_all_requests_for_admin()
        helpers = auth_service.list_helpers()
        return {
            "total_requests": len(reqs),
            "pending_requests": sum(1 for r in reqs if r.status == AssistanceStatus.PENDING),
            "accepted_or_in_progress": sum(
                1 for r in reqs if r.status in (AssistanceStatus.ACCEPTED, AssistanceStatus.IN_PROGRESS)
            ),
            "completed_requests": sum(1 for r in reqs if r.status == AssistanceStatus.COMPLETED),
            "rejected_requests": sum(1 for r in reqs if r.status == AssistanceStatus.REJECTED),
            "total_proposals": sum(len(r.proposals) for r in reqs),
            "total_helpers": len(helpers),
            "approved_helpers": sum(1 for h in helpers if h.helper_status.value == "APPROVED"),
            "pending_helpers": sum(1 for h in helpers if h.helper_status.value == "PENDING"),
        }

    def get_notifications(self, user: UserProfile) -> List[Dict[str, Any]]:
        """Builds real database-backed assistance notifications for Victims or Approved Helpers."""
        notifications: List[Dict[str, Any]] = []

        if user.role == UserRole.HELPER:
            reqs = self.list_helper_requests(user)
            for req in reqs:
                if req.status == AssistanceStatus.PENDING:
                    notifications.append({
                        "id": f"notif_pending_{req.id}",
                        "request_id": req.id,
                        "case_id": req.case_id,
                        "case_number": req.case_number,
                        "type": "INCOMING_REQUEST",
                        "severity": "HIGH" if req.urgency_level in ("HIGH", "CRITICAL") else "INFO",
                        "title": f"Incoming Request: {req.case_number}",
                        "message": f"{req.victim_name} requested {req.urgency_level} urgency assistance ({req.case_title}).",
                        "created_at": req.created_at.isoformat(),
                    })
                elif req.assigned_helper_id == user.id and req.accepted_at:
                    notifications.append({
                        "id": f"notif_assigned_{req.id}",
                        "request_id": req.id,
                        "case_id": req.case_id,
                        "case_number": req.case_number,
                        "type": "CASE_ASSIGNED",
                        "severity": "INFO",
                        "title": f"Assigned Case: {req.case_number}",
                        "message": f"Status: {req.status.value}. {req.progress_summary or 'Active assistance case.'}",
                        "created_at": (req.completed_at or req.accepted_at).isoformat(),
                    })

                for m in req.messages:
                    if m.sender_role == "VICTIM":
                        notifications.append({
                            "id": f"notif_msg_{m.id}",
                            "request_id": req.id,
                            "case_id": req.case_id,
                            "case_number": req.case_number,
                            "type": "VICTIM_MESSAGE",
                            "severity": "HIGH",
                            "title": f"Victim Reply on {req.case_number}",
                            "message": f"{m.sender_name}: {m.message_text}",
                            "created_at": m.created_at.isoformat(),
                        })

        elif user.role == UserRole.VICTIM:
            reqs = self.list_victim_requests(user.id)
            for req in reqs:
                if req.status == AssistanceStatus.REJECTED:
                    notifications.append({
                        "id": f"notif_rej_{req.id}",
                        "request_id": req.id,
                        "case_id": req.case_id,
                        "case_number": req.case_number,
                        "type": "REQUEST_REJECTED",
                        "severity": "WARNING",
                        "title": f"Assistance Declined ({req.case_number})",
                        "message": req.progress_summary or "Your assistance request was declined.",
                        "created_at": req.updated_at.isoformat(),
                    })
                elif req.accepted_at and req.assigned_helper:
                    notifications.append({
                        "id": f"notif_acc_{req.id}",
                        "request_id": req.id,
                        "case_id": req.case_id,
                        "case_number": req.case_number,
                        "type": "REQUEST_ACCEPTED",
                        "severity": "SUCCESS",
                        "title": f"Helper Assigned ({req.case_number})",
                        "message": f"{req.assigned_helper.full_name} accepted your assistance request.",
                        "created_at": req.accepted_at.isoformat(),
                    })

                for p in req.proposals:
                    notifications.append({
                        "id": f"notif_prop_{p.id}",
                        "request_id": req.id,
                        "case_id": req.case_id,
                        "case_number": req.case_number,
                        "type": "PROPOSAL_SUBMITTED",
                        "severity": "INFO",
                        "title": f"Action Proposal Ready ({req.case_number})",
                        "message": f"{p.helper_name} submitted an action plan ({p.estimated_timeline}).",
                        "created_at": p.created_at.isoformat(),
                    })

                for n in req.support_notes:
                    notifications.append({
                        "id": f"notif_note_{n.id}",
                        "request_id": req.id,
                        "case_id": req.case_id,
                        "case_number": req.case_number,
                        "type": "PROGRESS_UPDATE",
                        "severity": "INFO",
                        "title": f"Progress Update ({req.case_number})",
                        "message": f"{n.author_name}: {n.note_text}",
                        "created_at": n.created_at if isinstance(n.created_at, str) else n.created_at.isoformat(),
                    })

                if req.status == AssistanceStatus.COMPLETED and req.completed_at:
                    notifications.append({
                        "id": f"notif_done_{req.id}",
                        "request_id": req.id,
                        "case_id": req.case_id,
                        "case_number": req.case_number,
                        "type": "CASE_COMPLETED",
                        "severity": "SUCCESS",
                        "title": f"Assistance Completed ({req.case_number})",
                        "message": req.progress_summary or "Helper marked this assistance request as completed.",
                        "created_at": req.completed_at.isoformat(),
                    })

                for m in req.messages:
                    if m.sender_role == "HELPER":
                        notifications.append({
                            "id": f"notif_msg_{m.id}",
                            "request_id": req.id,
                            "case_id": req.case_id,
                            "case_number": req.case_number,
                            "type": "HELPER_MESSAGE",
                            "severity": "HIGH",
                            "title": f"Message from {m.sender_name} ({req.case_number})",
                            "message": m.message_text,
                            "created_at": m.created_at.isoformat(),
                        })

        notifications.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
        return notifications


assistance_service = AssistanceService()
