import io
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.core.rbac import require_admin, require_admin_header_or_query
from app.db.supabase_client import db_manager
from app.schemas.assistance import AssistanceRequestDetail, AssistanceStatus
from app.schemas.audit import AuditLogListResponse
from app.schemas.auth import HelperStatus, UserProfile
from app.schemas.common import ApiResponse
from app.schemas.complaint import ComplaintDocType, DocumentLanguage
from app.services.assistance_service import SupabaseStorageError, assistance_service
from app.services.audit_service import audit_service
from app.services.auth_service import HelperStatusConflictError, auth_service
from app.services.complaint_service import complaint_service
from app.services.dashboard_service import dashboard_service
from app.services.pdf_service import pdf_service
from app.services.r3_service import r3_service
from app.services.storage_service import storage_service

router = APIRouter()


class UpdateHelperStatusPayload(BaseModel):
    helper_status: HelperStatus


class UpdateCaseStatusPayload(BaseModel):
    status: str


def _mask_email(email: Optional[str]) -> Optional[str]:
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "***"
    else:
        masked_local = f"{local[0]}{'*' * min(4, len(local) - 2)}{local[-1]}"
    return f"{masked_local}@{domain}"


def _mask_phone(phone: Optional[str]) -> Optional[str]:
    if not phone:
        return None
    s = str(phone).strip()
    if len(s) <= 4:
        return "••••"
    prefix = s[:3] if s.startswith("+") else ""
    tail = s[-4:]
    return f"{prefix}{'•' * max(4, len(s) - len(prefix) - 4)}{tail}"


def _load_victim_directory() -> Dict[str, Dict[str, Optional[str]]]:
    """Builds a lightweight lookup of victim display name + masked contact info."""
    directory: Dict[str, Dict[str, Optional[str]]] = {}

    for _, rec in auth_service._mock_users.items():
        prof = rec.get("profile")
        if prof:
            directory[prof.id] = {
                "full_name": prof.full_name,
                "email_masked": _mask_email(prof.email),
                "phone_masked": _mask_phone(prof.phone_number),
                "bank_name": prof.bank_name,
            }

    client = db_manager.admin_client or db_manager.client
    if db_manager.is_connected and client:
        try:
            rows = (
                client.table("profiles")
                .select("id,full_name,email,phone_number,bank_name")
                .execute()
                .data
                or []
            )
            for row in rows:
                uid = str(row.get("id") or "")
                if not uid:
                    continue
                directory[uid] = {
                    "full_name": row.get("full_name") or "Citizen Complainant",
                    "email_masked": _mask_email(row.get("email")),
                    "phone_masked": _mask_phone(row.get("phone_number")),
                    "bank_name": row.get("bank_name"),
                }
        except Exception:
            pass

    return directory


def _safe_assistance_stats() -> Dict[str, Any]:
    """Returns real assistance + helper stats, degrading gracefully if assistance tables aren't migrated yet."""
    helpers = auth_service.list_helpers()
    helper_counts = {
        "total_helpers": len(helpers),
        "approved_helpers": sum(1 for h in helpers if h.helper_status == HelperStatus.APPROVED and h.is_active),
        "pending_helpers": sum(1 for h in helpers if h.helper_status == HelperStatus.PENDING),
        "rejected_helpers": sum(1 for h in helpers if h.helper_status == HelperStatus.REJECTED),
        "deactivated_helpers": sum(1 for h in helpers if h.helper_status == HelperStatus.DEACTIVATED or not h.is_active),
    }

    try:
        stats = assistance_service.get_admin_assistance_stats()
        stats.update(helper_counts)
        stats["assistance_schema_ready"] = True
        stats["schema_notice"] = None
        return stats
    except SupabaseStorageError as exc:
        return {
            "total_requests": 0,
            "pending_requests": 0,
            "accepted_or_in_progress": 0,
            "completed_requests": 0,
            "rejected_requests": 0,
            "total_proposals": 0,
            **helper_counts,
            "assistance_schema_ready": False,
            "schema_notice": str(exc),
        }


def _load_admin_case_detail(case_id: str) -> Optional[Dict[str, Any]]:
    """Loads a full case + its evidence items for Admin inspection without mutating victim ownership."""
    case_obj = None
    client = db_manager.admin_client or db_manager.client
    if db_manager.is_connected and client:
        try:
            res = (
                client.table("fraud_cases")
                .select("*")
                .eq("id", case_id)
                .limit(1)
                .execute()
            )
            if res.data:
                ev_res = (
                    client.table("evidence_files")
                    .select("*")
                    .eq("case_id", case_id)
                    .order("created_at")
                    .execute()
                )
                case_obj = dashboard_service._case_from_database_row(res.data[0], ev_res.data or [])
        except Exception:
            case_obj = None

    if case_obj is None and case_id in dashboard_service._cases:
        case_obj = dashboard_service._cases[case_id]
        case_obj.evidence_items = dashboard_service._evidence.get(case_id, case_obj.evidence_items or [])
        case_obj.evidence_count = len(case_obj.evidence_items)

    if case_obj is None:
        return None

    victim_dir = _load_victim_directory()
    v_info = victim_dir.get(case_obj.victim_id, {})
    is_sample = bool(getattr(case_obj, "is_sample_data", False)) or str(case_obj.case_number or "").startswith("GH-R3-")

    case_dict = {
        "id": case_obj.id,
        "case_number": case_obj.case_number,
        "title": case_obj.title,
        "fraud_category": case_obj.fraud_category,
        "fraud_description": case_obj.fraud_description,
        "incident_date": case_obj.incident_date,
        "incident_timestamp_utc": case_obj.incident_timestamp_utc,
        "transaction_id_utr": case_obj.transaction_id_utr,
        "amount_lost": float(case_obj.amount_lost or 0.0),
        "beneficiary_upi_id": case_obj.beneficiary_upi_id,
        "beneficiary_bank": case_obj.beneficiary_bank,
        "beneficiary_name": case_obj.beneficiary_name,
        "sender_upi_id_masked": _mask_email(case_obj.sender_upi_id) if case_obj.sender_upi_id else None,
        "upi_app": r3_service._resolve_upi_app(
            {
                "app_used": case_obj.app_used,
                "title": case_obj.title,
                "fraud_description": case_obj.fraud_description,
            }
        ),
        "status": case_obj.status.value if hasattr(case_obj.status, "value") else str(case_obj.status),
        "golden_hour_active": bool(case_obj.golden_hour_active),
        "is_sample_data": is_sample,
        "created_at": case_obj.created_at.isoformat() if hasattr(case_obj.created_at, "isoformat") else str(case_obj.created_at),
        "updated_at": case_obj.updated_at.isoformat() if hasattr(case_obj.updated_at, "isoformat") else str(case_obj.updated_at),
        "victim_summary": {
            "victim_id": case_obj.victim_id,
            "full_name": "Demo Victim (R3 Sample Dataset)" if is_sample else (v_info.get("full_name") or "Citizen Complainant"),
            "email_masked": None if is_sample else (v_info.get("email_masked") or _mask_email(case_obj.contact_email)),
            "phone_masked": None if is_sample else (v_info.get("phone_masked") or _mask_phone(case_obj.contact_phone)),
            "bank_name": v_info.get("bank_name"),
        },
        "evidence_items": [
            {
                "id": ev.id,
                "file_name": ev.file_name,
                "category": ev.category.value if hasattr(ev.category, "value") else str(ev.category),
                "description": ev.description,
                "content_type": ev.content_type,
                "file_size_bytes": ev.file_size_bytes,
                "storage_location": ev.storage_location,
                "created_at": ev.created_at.isoformat() if hasattr(ev.created_at, "isoformat") else str(ev.created_at),
                "has_preview": True,
            }
            for ev in (case_obj.evidence_items or [])
        ],
        "available_reports": [
            {"doc_type": ComplaintDocType.HELPLINE_1930_SCRIPT.value, "label": "1930 Helpline Speaking Script"},
            {"doc_type": ComplaintDocType.CYBERCRIME_PORTAL_DRAFT.value, "label": "Cybercrime Portal Complaint Dossier"},
            {"doc_type": ComplaintDocType.BANK_FRAUD_COMPLAINT.value, "label": "Bank Fraud Dispute Letter"},
            {"doc_type": ComplaintDocType.BANK_FREEZE_REQUEST.value, "label": "Bank Account Freeze / Lien Requisition"},
            {"doc_type": ComplaintDocType.SUPPORTING_EVIDENCE_SUMMARY.value, "label": "Supporting Evidence Summary"},
        ],
    }
    return case_dict


@router.get("/analytics", response_model=ApiResponse[dict])
def get_admin_analytics(
    range_days: Optional[int] = Query(None, ge=1, le=3650),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    dataset: str = Query("all", description="all | real | sample"),
    admin: UserProfile = Depends(require_admin),
):
    """Admin-only: Real database analytics, daily/weekly/monthly trends, UPI app breakdown, R3 clusters, alerts, and helper stats."""
    asst_stats = _safe_assistance_stats()
    analytics = r3_service.get_admin_analytics(
        assistance_stats=asst_stats,
        range_days=range_days,
        start_date=start_date,
        end_date=end_date,
        dataset=dataset,
    )
    return ApiResponse(
        success=True,
        message="Admin analytics computed from live database records.",
        data=analytics,
    )


@router.get("/cases", response_model=ApiResponse[dict])
def list_admin_cases(
    search: str = Query("", description="Search case number, title, UPI ID, UTR, or victim"),
    category: str = Query("ALL"),
    status_filter: str = Query("ALL"),
    dataset: str = Query("all", description="all | real | sample"),
    sort_by: str = Query("created_at"),
    sort_dir: str = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    admin: UserProfile = Depends(require_admin),
):
    """Admin-only: Searchable, filterable, sortable, paginated fraud case management table with masked victim details."""
    all_cases = r3_service._load_all_cases()
    categories_available = sorted({str(c.get("fraud_category") or "OTHER") for c in all_cases})
    victim_dir = _load_victim_directory()

    enriched: List[Dict[str, Any]] = []
    for c in all_cases:
        is_sample = bool(c.get("is_sample_data"))
        v_info = victim_dir.get(str(c.get("victim_id") or ""), {})
        victim_name = "Demo Victim (Sample)" if is_sample else (v_info.get("full_name") or "Citizen Complainant")
        item = {
            **c,
            "upi_app": r3_service._resolve_upi_app(c),
            "victim_name": victim_name,
            "victim_email_masked": None if is_sample else v_info.get("email_masked"),
            "victim_phone_masked": None if is_sample else v_info.get("phone_masked"),
        }
        enriched.append(item)

    ds = (dataset or "all").strip().lower()
    if ds == "real":
        enriched = [c for c in enriched if not c.get("is_sample_data")]
    elif ds == "sample":
        enriched = [c for c in enriched if c.get("is_sample_data")]

    if search.strip():
        q = search.strip().lower()
        enriched = [
            c
            for c in enriched
            if q in (c.get("case_number") or "").lower()
            or q in (c.get("title") or "").lower()
            or q in (c.get("beneficiary_upi_id") or "").lower()
            or q in (c.get("transaction_id_utr") or "").lower()
            or q in (c.get("fraud_category") or "").lower()
            or q in (c.get("victim_name") or "").lower()
        ]

    if category != "ALL":
        enriched = [c for c in enriched if (c.get("fraud_category") or "") == category]

    if status_filter != "ALL":
        enriched = [c for c in enriched if (c.get("status") or "") == status_filter]

    reverse = sort_dir.lower() != "asc"
    if sort_by == "amount_lost":
        enriched.sort(key=lambda c: float(c.get("amount_lost") or 0.0), reverse=reverse)
    elif sort_by == "case_number":
        enriched.sort(key=lambda c: str(c.get("case_number") or ""), reverse=reverse)
    elif sort_by == "status":
        enriched.sort(key=lambda c: str(c.get("status") or ""), reverse=reverse)
    elif sort_by == "incident_date":
        enriched.sort(key=lambda c: str(c.get("incident_date") or c.get("created_at") or ""), reverse=reverse)
    else:
        enriched.sort(key=lambda c: str(c.get("created_at") or c.get("incident_date") or ""), reverse=reverse)

    total = len(enriched)
    total_pages = max(1, (total + page_size - 1) // page_size)
    safe_page = min(page, total_pages)
    start = (safe_page - 1) * page_size
    items = enriched[start : start + page_size]

    return ApiResponse(
        success=True,
        message=f"Showing {len(items)} of {total} cases.",
        data={
            "items": items,
            "total": total,
            "page": safe_page,
            "page_size": page_size,
            "total_pages": total_pages,
            "categories": categories_available,
        },
    )


@router.get("/cases/{case_id}", response_model=ApiResponse[dict])
def get_admin_case_detail(case_id: str, admin: UserProfile = Depends(require_admin)):
    """Admin-only: Case detail view with masked victim PII, attached evidence metadata, and complaint reports."""
    detail = _load_admin_case_detail(case_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")
    return ApiResponse(
        success=True,
        message="Admin case detail retrieved.",
        data=detail,
    )


@router.get("/cases/{case_id}/evidence/{evidence_id}/preview")
def admin_preview_case_evidence(
    case_id: str,
    evidence_id: str,
    admin: UserProfile = Depends(require_admin_header_or_query),
):
    """Admin-authorised secure evidence preview stream."""
    detail = _load_admin_case_detail(case_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")

    case_obj = dashboard_service._cases.get(case_id)
    ev_items = case_obj.evidence_items if case_obj else []
    target = next((ev for ev in ev_items if ev.id == evidence_id), None)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence item not found.")

    content = storage_service.get_file_content(target.storage_path)
    if not content:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence file content unavailable.")

    audit_service.record_event(
        actor_user_id=admin.id,
        actor_role=admin.role.value,
        action="ADMIN_EVIDENCE_ACCESSED",
        resource_type="evidence_file",
        resource_id=evidence_id,
        result="SUCCESS",
        metadata={"case_id": case_id},
    )

    return Response(content=content, media_type=target.content_type or "application/octet-stream")


@router.get("/cases/{case_id}/complaints/{doc_type}/pdf")
def admin_download_case_complaint_pdf(
    case_id: str,
    doc_type: ComplaintDocType,
    language: Optional[str] = Query("en"),
    admin: UserProfile = Depends(require_admin_header_or_query),
):
    """Admin-authorised complaint PDF generation/download for a case."""
    detail = _load_admin_case_detail(case_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")

    try:
        lang_enum = DocumentLanguage((language or "en").lower())
    except ValueError:
        lang_enum = DocumentLanguage.EN

    bundle = complaint_service.get_or_generate_bundle(case_id=case_id, language=lang_enum, user=None)
    doc_key = doc_type.value
    if doc_key not in bundle.documents:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Document type '{doc_key}' not found.")

    doc = bundle.documents[doc_key]
    pdf_bytes = pdf_service.generate_complaint_pdf(
        case_number=bundle.case_number,
        doc_type=doc_type,
        title=doc.title,
        content=doc.content,
        structured_fields=doc.structured_fields,
        missing_fields=doc.missing_fields,
        action_items=doc.action_items,
        language=lang_enum,
    )
    audit_service.record_event(
        actor_user_id=admin.id,
        actor_role=admin.role.value,
        action="ADMIN_COMPLAINT_PDF_ACCESSED",
        resource_type="complaint_pdf",
        resource_id=f"{case_id}:{doc_type.value}",
        result="SUCCESS",
        metadata={"language": lang_enum.value},
    )
    filename = f"{bundle.case_number}_{doc_type.value.lower()}_{lang_enum.value}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )


@router.patch("/cases/{case_id}/status", response_model=ApiResponse[dict])
def update_admin_case_status(
    case_id: str,
    payload: UpdateCaseStatusPayload,
    admin: UserProfile = Depends(require_admin),
):
    """Admin-only: Update case status."""
    from app.schemas.dashboard import CaseStatus

    try:
        validated_status = CaseStatus(payload.status)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid case status '{payload.status}'.",
        )

    updated = False
    if db_manager.is_connected and db_manager.admin_client:
        try:
            res = (
                db_manager.admin_client.table("fraud_cases")
                .update({"status": validated_status.value})
                .eq("id", case_id)
                .execute()
            )
            if res.data:
                updated = True
        except Exception:
            pass

    if case_id in dashboard_service._cases:
        dashboard_service._cases[case_id].status = validated_status
        dashboard_service._save_to_disk()
        updated = True

    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")

    audit_service.record_event(
        actor_user_id=admin.id,
        actor_role=admin.role.value,
        action="ADMIN_CASE_STATUS_UPDATED",
        resource_type="fraud_case",
        resource_id=case_id,
        result="SUCCESS",
        metadata={"new_status": validated_status.value},
    )

    return ApiResponse(
        success=True,
        message=f"Case status updated to {validated_status.value}.",
        data={"case_id": case_id, "status": validated_status.value},
    )


@router.get("/helpers", response_model=ApiResponse[List[UserProfile]])
def list_helpers_for_admin(admin: UserProfile = Depends(require_admin)):
    """Admin-only: List all Helper accounts with approval & active status."""
    helpers = auth_service.list_helpers()
    return ApiResponse(success=True, message=f"Found {len(helpers)} helper account(s).", data=helpers)


@router.get("/helpers/activity", response_model=ApiResponse[dict])
def get_helpers_activity_summary(admin: UserProfile = Depends(require_admin)):
    """Admin-only: Per-helper assistance activity and history."""
    helpers = auth_service.list_helpers()
    by_helper: Dict[str, Dict[str, Any]] = {
        h.id: {
            "helper_id": h.id,
            "assigned_total": 0,
            "active_count": 0,
            "completed_count": 0,
            "rejected_count": 0,
            "proposals_submitted": 0,
            "recent_history": [],
        }
        for h in helpers
    }

    schema_ready = True
    schema_notice = None
    try:
        all_reqs = assistance_service.list_all_requests_for_admin()
        for req in all_reqs:
            if req.assigned_helper_id and req.assigned_helper_id in by_helper:
                entry = by_helper[req.assigned_helper_id]
                entry["assigned_total"] += 1
                if req.status in (AssistanceStatus.ACCEPTED, AssistanceStatus.IN_PROGRESS):
                    entry["active_count"] += 1
                elif req.status == AssistanceStatus.COMPLETED:
                    entry["completed_count"] += 1
                entry["proposals_submitted"] += sum(
                    1 for p in req.proposals if p.helper_id == req.assigned_helper_id
                )
                entry["recent_history"].append(
                    {
                        "request_id": req.id,
                        "case_number": req.case_number,
                        "case_title": req.case_title,
                        "status": req.status.value,
                        "updated_at": req.updated_at.isoformat(),
                    }
                )
            for rej_id in (req.rejected_by_helper_ids or []):
                if rej_id in by_helper:
                    by_helper[rej_id]["rejected_count"] += 1
    except SupabaseStorageError as exc:
        schema_ready = False
        schema_notice = str(exc)

    return ApiResponse(
        success=True,
        message="Helper activity summary retrieved.",
        data={
            "assistance_schema_ready": schema_ready,
            "schema_notice": schema_notice,
            "by_helper": by_helper,
        },
    )


@router.patch("/helpers/{helper_id}/status", response_model=ApiResponse[UserProfile])
def update_helper_approval_status(
    helper_id: str,
    payload: UpdateHelperStatusPayload,
    admin: UserProfile = Depends(require_admin),
):
    """Admin-only: Approve, reject, activate, or deactivate a Helper account."""
    try:
        updated = auth_service.update_helper_status(helper_id, payload.helper_status, admin.id)
        audit_service.record_event(
            actor_user_id=admin.id,
            actor_role=admin.role.value,
            action="HELPER_STATUS_CHANGED",
            resource_type="helper_account",
            resource_id=helper_id,
            result="SUCCESS",
            metadata={"new_status": updated.helper_status.value, "is_active": updated.is_active},
        )
        return ApiResponse(
            success=True,
            message=f"Helper status updated to {updated.helper_status.value}.",
            data=updated,
        )
    except HelperStatusConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))


@router.get("/assistance", response_model=ApiResponse[List[AssistanceRequestDetail]])
def list_all_assistance_for_admin(
    status_filter: str = Query("ALL"),
    admin: UserProfile = Depends(require_admin),
):
    """Admin-only: Monitor all victim assistance requests, assigned helpers, proposals, and progress."""
    try:
        items = assistance_service.list_all_requests_for_admin()
        if status_filter and status_filter != "ALL":
            items = [i for i in items if i.status.value == status_filter]
        return ApiResponse(success=True, message=f"Retrieved {len(items)} assistance request(s).", data=items)
    except SupabaseStorageError as exc:
        return ApiResponse(
            success=True,
            message=str(exc),
            data=[],
        )


@router.get("/audit-logs", response_model=ApiResponse[AuditLogListResponse])
def list_security_audit_logs(
    action: str = Query("ALL"),
    result: str = Query("ALL"),
    actor_role: str = Query("ALL"),
    search: str = Query(""),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    admin: UserProfile = Depends(require_admin),
):
    """Admin-only: Read-only access to the tamper-resistant R4 security & governance audit trail."""
    logs = audit_service.list_logs(
        action=action,
        result_filter=result,
        actor_role=actor_role,
        search=search,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        success=True,
        message=f"Retrieved {len(logs.items)} of {logs.total} audit entry/entries.",
        data=logs,
    )
