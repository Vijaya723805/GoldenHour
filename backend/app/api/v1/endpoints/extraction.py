import json
from pathlib import Path
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from app.core.rate_limit import rate_limit
from app.core.rbac import require_victim, verify_victim_case_ownership
from app.schemas.auth import UserProfile
from app.schemas.common import ApiResponse
from app.schemas.extraction import EvidenceExtractionResult, UserVerificationRequest
from app.services.audit_service import audit_service
from app.services.dashboard_service import dashboard_service
from app.services.extraction_service import extraction_service

router = APIRouter()


@router.post(
    "/cases/{case_id}/evidence/{evidence_id}/extract",
    response_model=ApiResponse[EvidenceExtractionResult],
    dependencies=[Depends(rate_limit("ai_extraction", "RATE_LIMIT_EXTRACTION_MAX", 60))],
)
def run_evidence_extraction(
    case_id: str,
    evidence_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """
    Executes AI-powered evidence extraction (Claude Vision + OCR + Pydantic validation)
    strictly on the owning victim's evidence item.
    """
    verify_victim_case_ownership(case_id, victim, action_label="RUN_EVIDENCE_EXTRACTION")

    evidence_items = dashboard_service.get_case_evidence(case_id, victim.id)
    target = next((e for e in evidence_items if e.id == evidence_id), None)

    file_path = target.storage_path if target else ""
    file_name = target.file_name if target else "evidence_screenshot.png"
    category = target.category.value if target else "UPI_RECEIPT"

    extraction = extraction_service.extract_evidence(
        case_id=case_id,
        evidence_id=evidence_id,
        file_path=file_path,
        file_name=file_name,
        category=category,
    )

    audit_service.record_event(
        actor_user_id=victim.id,
        actor_role=victim.role.value,
        action="AI_EXTRACTION_RUN",
        resource_type="evidence_file",
        resource_id=evidence_id,
        result="SUCCESS",
        metadata={"case_id": case_id},
    )

    return ApiResponse(
        success=True,
        message="AI evidence extraction completed successfully.",
        data=extraction,
    )


@router.get("/cases/{case_id}/evidence/{evidence_id}/extraction", response_model=ApiResponse[EvidenceExtractionResult])
def get_evidence_extraction(
    case_id: str,
    evidence_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Retrieves saved extraction results for the owning victim's evidence file."""
    verify_victim_case_ownership(case_id, victim, action_label="VIEW_EVIDENCE_EXTRACTION")

    res = extraction_service.get_extraction(evidence_id)
    if not res:
        evidence_items = dashboard_service.get_case_evidence(case_id, victim.id)
        target = next((e for e in evidence_items if e.id == evidence_id), None)
        if target:
            res = extraction_service.extract_evidence(
                case_id=case_id,
                evidence_id=evidence_id,
                file_path=target.storage_path,
                file_name=target.file_name,
                category=target.category.value,
            )
        else:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence item not found")

    return ApiResponse(
        success=True,
        message="Extraction result retrieved.",
        data=res,
    )


@router.get("/cases/{case_id}/extractions", response_model=ApiResponse[List[EvidenceExtractionResult]])
def get_case_extractions(
    case_id: str,
    victim: UserProfile = Depends(require_victim),
):
    """Retrieves all extraction results for evidence items attached to the owning victim's case."""
    verify_victim_case_ownership(case_id, victim, action_label="LIST_CASE_EXTRACTIONS")

    items = extraction_service.get_case_extractions(case_id)
    return ApiResponse(
        success=True,
        message="Case extractions retrieved.",
        data=items,
    )


@router.post("/cases/{case_id}/evidence/{evidence_id}/verify", response_model=ApiResponse[EvidenceExtractionResult])
def verify_extraction_data(
    case_id: str,
    evidence_id: str,
    req: UserVerificationRequest,
    victim: UserProfile = Depends(require_victim),
):
    """Complainant human-in-the-loop review and correction endpoint for owning victim only."""
    verify_victim_case_ownership(case_id, victim, action_label="VERIFY_EXTRACTION")

    try:
        updated = extraction_service.verify_and_correct_extraction(evidence_id, req)
        from app.schemas.dashboard import ConfirmCaseDetailsRequest
        from app.services.dashboard_service import parse_timestamp_to_utc_iso

        tx = updated.transaction_info
        ts_utc = parse_timestamp_to_utc_iso(
            date_str=tx.transaction_date.value,
            time_str=tx.transaction_time.value,
        )
        dashboard_service.confirm_case_details(
            case_id=case_id,
            victim_id=victim.id,
            req=ConfirmCaseDetailsRequest(
                transaction_id_utr=tx.transaction_id_utr.value,
                amount_lost=tx.amount.value,
                transaction_date=tx.transaction_date.value,
                transaction_time=tx.transaction_time.value,
                beneficiary_upi_id=tx.beneficiary_upi_id.value,
                beneficiary_bank=tx.beneficiary_bank.value,
                incident_timestamp_utc=ts_utc,
                incident_timestamp_confirmed=bool(ts_utc and req.user_verified),
                extraction_confirmed=req.user_verified,
            ),
        )
        audit_service.record_event(
            actor_user_id=victim.id,
            actor_role=victim.role.value,
            action="AI_EXTRACTION_VERIFIED",
            resource_type="evidence_file",
            resource_id=evidence_id,
            result="SUCCESS",
            metadata={"case_id": case_id, "user_verified": req.user_verified},
        )
        return ApiResponse(
            success=True,
            message="Complainant verification and corrections saved.",
            data=updated,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/evaluation-report")
def get_evaluation_report():
    """Returns the R1.2 40-screenshot extraction accuracy evaluation report."""
    report_path = Path(__file__).resolve().parent.parent.parent.parent.parent / "evaluation" / "reports" / "accuracy_report.json"
    if not report_path.exists():
        from evaluation.evaluate_extraction import run_evaluation
        report = run_evaluation(save_report=True)
    else:
        with open(report_path, "r", encoding="utf-8") as f:
            report = json.load(f)
    return ApiResponse(
        success=True,
        message="40-screenshot extraction accuracy report loaded.",
        data=report
    )


@router.get("/evaluation-report/download")
def download_evaluation_report(format: str = Query("csv")):
    """Downloads the R1.2 40-screenshot accuracy report in CSV or JSON format."""
    reports_dir = Path(__file__).resolve().parent.parent.parent.parent.parent / "evaluation" / "reports"
    fmt = format.lower().strip()
    if fmt == "json":
        target = reports_dir / "accuracy_report.json"
        if not target.exists():
            from evaluation.evaluate_extraction import run_evaluation
            run_evaluation(save_report=True)
        content = target.read_bytes()
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="goldenhour_r1_accuracy_report.json"'}
        )

    target = reports_dir / "accuracy_report.csv"
    if not target.exists():
        from evaluation.evaluate_extraction import run_evaluation
        run_evaluation(save_report=True)
    content = target.read_bytes()
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="goldenhour_r1_accuracy_report.csv"'}
    )


@router.get("/realistic-evaluation-report")
def get_realistic_evaluation_report():
    """Returns the 80-sample realistic multi-metric OCR, extraction, classification & fraud evaluation report."""
    report_path = Path(__file__).resolve().parent.parent.parent.parent.parent / "evaluation" / "reports" / "realistic_evaluation_report.json"
    if not report_path.exists():
        from evaluation.evaluate_realistic import run_realistic_evaluation
        report = run_realistic_evaluation(save_report=True)
    else:
        with open(report_path, "r", encoding="utf-8") as f:
            report = json.load(f)
    return ApiResponse(
        success=True,
        message="Realistic 80-sample evaluation report loaded.",
        data=report
    )


@router.get("/realistic-evaluation-report/download")
def download_realistic_evaluation_report(format: str = Query("json")):
    """Downloads the 80-sample realistic evaluation report in CSV, JSON, or Markdown format."""
    reports_dir = Path(__file__).resolve().parent.parent.parent.parent.parent / "evaluation" / "reports"
    fmt = format.lower().strip()
    ext_map = {
        "json": ("realistic_evaluation_report.json", "application/json"),
        "csv": ("realistic_evaluation_report.csv", "text/csv"),
        "md": ("realistic_evaluation_report.md", "text/markdown"),
    }
    filename, media_type = ext_map.get(fmt, ext_map["json"])
    target = reports_dir / filename
    if not target.exists():
        from evaluation.evaluate_realistic import run_realistic_evaluation
        run_realistic_evaluation(save_report=True)
    content = target.read_bytes()
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


@router.get("/sample", response_model=ApiResponse[EvidenceExtractionResult])
def get_sample_extraction():
    """Returns sample pre-analyzed PhonePe receipt extraction for testing and presentation."""
    res = extraction_service.get_extraction("ev_101_1")
    return ApiResponse(
        success=True,
        message="Sample extraction loaded.",
        data=res
    )
