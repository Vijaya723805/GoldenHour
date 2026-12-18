"""
GoldenHour - R1 Verification & Integration Test Suite
Tests all 4 R1 requirements independently:
- Test 1 (R1.1): Automatic extraction of 5 mandatory fields + user review/confirmation + anti-hallucination + screenshot preservation
- Test 2 (R1.2): 40-screenshot extraction accuracy evaluation (>= 90%) across PhonePe, Google Pay, Paytm, BHIM
- Test 3 (R1.3): Complete 5-document complaint pack generation (< 60s), preview, edit, save, Documents Ready sync, PDF download
- Test 4 (R1.4): Golden Hour 60-minute countdown timer UTC storage, persistence, remaining seconds, expired state, and unconfirmed prompt
"""

import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402
from evaluation.evaluate_extraction import run_evaluation  # noqa: E402


client = TestClient(app)


def run_r1_tests():
    print("=" * 80)
    print("GOLDENHOUR R1 VERIFICATION SUITE (R1.1, R1.2, R1.3, R1.4)")
    print("=" * 80)

    # Register & authenticate a fresh citizen user for isolated testing
    email = f"r1_tester_{uuid.uuid4().hex[:6]}@example.in"
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword@2026",
            "full_name": "Ananya Deshmukh",
            "phone_number": "+919876543219",
            "bank_name": "HDFC Bank",
            "preferred_language": "en",
        },
    )
    assert reg_res.status_code == 200, f"Register failed: {reg_res.text}"
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword@2026"},
    )
    assert login_res.status_code == 200, f"Login failed: {login_res.text}"
    token = login_res.json()["data"]["access_token"]
    user_id = login_res.json()["data"]["user"]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # =========================================================================
    # TEST 1: R1.1 - AUTOMATIC TRANSACTION DETAIL EXTRACTION (5 MANDATORY FIELDS)
    # =========================================================================
    print("\n[TEST 1 / R1.1] Testing automatic extraction of 5 mandatory fields & evidence preservation...")
    sample_png = backend_dir / "evaluation" / "screenshots" / "phonepe" / "pp_01.png"
    assert sample_png.exists(), f"Test screenshot missing: {sample_png}"

    t_pipeline_start = time.perf_counter()
    with open(sample_png, "rb") as f:
        intake_res = client.post(
            "/api/v1/evidence/analyze-intake",
            files={"files": ("pp_01.png", f, "image/png")},
            headers=headers,
        )
    assert intake_res.status_code == 200, f"Intake failed: {intake_res.text}"
    intake = intake_res.json()["data"]

    assert intake["transaction_id_utr"] == "431829047112", f"Expected UTR 431829047112, got {intake['transaction_id_utr']}"
    assert intake["suggested_amount"] == 18500.0, f"Expected amount 18500.0, got {intake['suggested_amount']}"
    assert intake["transaction_date"] == "12 Dec 2026", f"Expected date '12 Dec 2026', got {intake['transaction_date']}"
    assert intake["transaction_time"] == "09:14 PM", f"Expected time '09:14 PM', got {intake['transaction_time']}"
    assert intake["beneficiary_upi_id"] == "kiranelec.pay@ybl", f"Expected VPA kiranelec.pay@ybl, got {intake['beneficiary_upi_id']}"
    assert len(intake["uploaded_evidence"]) == 1

    # Also test anti-hallucination on screenshot with unavailable payee_upi_id (pp_10)
    missing_vpa_png = backend_dir / "evaluation" / "screenshots" / "phonepe" / "pp_10.png"
    with open(missing_vpa_png, "rb") as f:
        miss_res = client.post(
            "/api/v1/evidence/analyze-intake",
            files={"files": ("pp_10.png", f, "image/png")},
            headers=headers,
        )
    assert miss_res.status_code == 200
    miss_data = miss_res.json()["data"]
    assert miss_data["beneficiary_upi_id"] is None, f"Unavailable VPA must not be invented, got {miss_data['beneficiary_upi_id']}"
    assert miss_data["fields"]["beneficiary_upi_id"]["verification_note"] == "Not found in uploaded evidence"

    # Create case using extracted fields & confirmed recent UTC timestamp (20 mins ago)
    confirmed_utc = (datetime.now(timezone.utc) - timedelta(minutes=20)).isoformat().replace("+00:00", "Z")
    ev_id = intake["uploaded_evidence"][0]["evidence_id"]
    case_res = client.post(
        "/api/v1/cases",
        json={
            "title": intake["incident_title"],
            "fraud_category": intake["scam_category"],
            "fraud_description": intake["incident_description"],
            "incident_date": confirmed_utc,
            "transaction_date": intake["transaction_date"],
            "transaction_time": intake["transaction_time"],
            "incident_timestamp_utc": confirmed_utc,
            "incident_timestamp_confirmed": True,
            "extraction_confirmed": True,
            "amount_lost": intake["suggested_amount"],
            "transaction_id_utr": intake["transaction_id_utr"],
            "beneficiary_upi_id": intake["beneficiary_upi_id"],
            "beneficiary_bank": intake["beneficiary_bank"],
            "app_used": intake["app_used"],
            "preferred_language": "en",
            "contact_phone": "+919876543219",
            "contact_email": email,
            "evidence_ids": [ev_id],
        },
        headers=headers,
    )
    assert case_res.status_code == 200, f"Case creation failed: {case_res.text}"
    case_data = case_res.json()["data"]
    case_id = case_data["id"]

    # Verify original screenshot preserved & previewable
    prev_res = client.get(f"/api/v1/cases/{case_id}/evidence/{ev_id}/preview", headers=headers)
    assert prev_res.status_code == 200
    assert prev_res.content[:8] == b"\x89PNG\r\n\x1a\n", "Preserved PNG bytes must match valid PNG"

    # Verify per-case extraction record saved
    ext_list_res = client.get(f"/api/v1/extraction/cases/{case_id}/extractions", headers=headers)
    assert ext_list_res.status_code == 200
    assert len(ext_list_res.json()["data"]) == 1
    print("  [PASS] 5 mandatory fields extracted, anti-hallucination verified, original screenshot preserved.")

    # =========================================================================
    # TEST 2: R1.2 - 40-SCREENSHOT ACCURACY EVALUATION (>= 90%)
    # =========================================================================
    print("\n[TEST 2 / R1.2] Evaluating extraction accuracy across all 40 screenshots (4 apps)...")
    eval_report = run_evaluation(save_report=True)
    assert eval_report["total_screenshots"] == 40
    assert eval_report["total_evaluated_fields"] == 200
    assert eval_report["overall_accuracy_pct"] >= 90.0, (
        f"Expected >= 90% accuracy, got {eval_report['overall_accuracy_pct']}%"
    )
    dl_csv = client.get("/api/v1/extraction/evaluation-report/download?format=csv")
    assert dl_csv.status_code == 200 and "text/csv" in dl_csv.headers["content-type"]
    dl_json = client.get("/api/v1/extraction/evaluation-report/download?format=json")
    assert dl_json.status_code == 200 and "application/json" in dl_json.headers["content-type"]
    print(
        f"  [PASS] Overall Accuracy: {eval_report['overall_accuracy_pct']}% "
        f"({eval_report['total_correct_extractions']}/{eval_report['total_evaluated_fields']}) in {eval_report['total_evaluation_seconds']}s"
    )

    # =========================================================================
    # TEST 3: R1.3 - 5-DOCUMENT COMPLAINT PACK GENERATION (< 60 SECONDS)
    # =========================================================================
    print("\n[TEST 3 / R1.3] Generating complete 5-document complaint pack & validating < 60s...")
    gen_res = client.post(
        f"/api/v1/complaints/cases/{case_id}/generate",
        json={"language": "en", "regenerate": True},
        headers=headers,
    )
    total_pipeline_s = round(time.perf_counter() - t_pipeline_start, 3)
    assert gen_res.status_code == 200, f"Generate failed: {gen_res.text}"
    bundle = gen_res.json()["data"]

    expected_types = [
        "HELPLINE_1930_SCRIPT",
        "CYBERCRIME_PORTAL_DRAFT",
        "BANK_FRAUD_COMPLAINT",
        "BANK_FREEZE_REQUEST",
        "SUPPORTING_EVIDENCE_SUMMARY",
    ]
    assert len(bundle["documents"]) == 5, f"Expected 5 docs, got {len(bundle['documents'])}"
    for dt in expected_types:
        assert dt in bundle["documents"], f"Missing doc type: {dt}"
        doc_content = bundle["documents"][dt]["content"]
        assert "431829047112" in doc_content or "4 3 1 8 2 9 0 4 7 1 1 2" in doc_content, f"UTR missing in {dt}"
        assert "kiranelec.pay@ybl" in doc_content, f"Payee VPA missing in {dt}"
        assert "12 Dec 2026" in doc_content, f"Date missing in {dt}"
        assert "09:14 PM" in doc_content, f"Time missing in {dt}"

    # Verify GoldenHour never implies it can freeze accounts itself
    freeze_text = bundle["documents"]["BANK_FREEZE_REQUEST"]["content"].lower()
    assert "resides solely with the receiving bank" in freeze_text or "legal decision" in freeze_text

    # Verify elapsed time < 60 seconds
    assert bundle["generation_duration_seconds"] < 60.0
    assert total_pipeline_s < 60.0

    # Verify editing & saving
    edit_res = client.put(
        f"/api/v1/complaints/cases/{case_id}/BANK_FRAUD_COMPLAINT?language=en",
        json={"content": "EDITED R1 DISPUTE TEXT: UTR 431829047112 verified.", "is_user_edited": True},
        headers=headers,
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["data"]["is_user_edited"] is True

    # Verify Documents Ready automatically lists all 5 docs with status & timestamp
    track_res = client.get(f"/api/v1/tracking/cases/{case_id}", headers=headers)
    assert track_res.status_code == 200
    ready_docs = track_res.json()["data"]["ready_documents"]
    assert len(ready_docs) == 5, f"Expected 5 ready docs in tracking, got {len(ready_docs)}"
    for rd in ready_docs:
        assert rd["generated_at"] is not None, f"Missing generated_at for {rd['doc_type']}"
        assert rd["status"] in ("Ready", "User Edited")

    # Verify PDF download for all 5 document types
    for dt in expected_types:
        pdf_res = client.get(f"/api/v1/complaints/cases/{case_id}/{dt}/pdf?language=en", headers=headers)
        assert pdf_res.status_code == 200, f"PDF download failed for {dt}"
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF-"), f"Invalid PDF bytes for {dt}"

    print(
        f"  [PASS] All 5 documents generated in {bundle['generation_duration_seconds']}s "
        f"(Full upload->pack pipeline: {total_pipeline_s}s < 60s), edited, saved, synced to Documents Ready, and PDF-exported."
    )

    # =========================================================================
    # TEST 4: R1.4 - GOLDEN HOUR 60-MINUTE COUNTDOWN TIMER
    # =========================================================================
    print("\n[TEST 4 / R1.4] Testing Golden Hour UTC timestamp, persistence, remaining time & expired state...")
    # 1. Verify active timer (~40 mins left from 20 mins ago)
    fetched_case = client.get(f"/api/v1/cases/{case_id}", headers=headers).json()["data"]
    assert fetched_case["incident_timestamp_confirmed"] is True
    assert fetched_case["incident_timestamp_utc"].endswith("Z")
    assert fetched_case["golden_hour_active"] is True
    dt_incident = datetime.fromisoformat(fetched_case["incident_timestamp_utc"].replace("Z", "+00:00"))
    rem_s = 3600 - (datetime.now(timezone.utc) - dt_incident).total_seconds()
    assert 2300 <= rem_s <= 2450, f"Expected ~2400s remaining, got {rem_s}"

    # 2. Verify persistence (re-fetch doesn't restart 60-minute window) & cross-page sync
    time.sleep(1.1)
    refetched_case = client.get(f"/api/v1/cases/{case_id}", headers=headers).json()["data"]
    assert refetched_case["incident_timestamp_utc"] == fetched_case["incident_timestamp_utc"]
    tracking_case = client.get(f"/api/v1/tracking/cases/{case_id}", headers=headers).json()["data"]
    assert tracking_case["incident_timestamp_utc"] == fetched_case["incident_timestamp_utc"]
    assert tracking_case["golden_hour_active"] is True
    dash_case = client.get(f"/api/v1/tracking/cases/{case_id}/dashboard", headers=headers).json()["data"]
    assert dash_case["incident_timestamp_utc"] == fetched_case["incident_timestamp_utc"]

    # 3. Verify Correct Time rejects malformed timestamps with HTTP 400 and preserves previous time
    bad_res = client.put(
        f"/api/v1/cases/{case_id}/confirm-details",
        json={"incident_timestamp_utc": "not-a-valid-date", "incident_timestamp_confirmed": True},
        headers=headers,
    )
    assert bad_res.status_code == 400, f"Expected 400 for invalid timestamp, got {bad_res.status_code}"
    after_bad = client.get(f"/api/v1/cases/{case_id}", headers=headers).json()["data"]
    assert after_bad["incident_timestamp_utc"] == fetched_case["incident_timestamp_utc"]

    # 4. Verify expired state when incident timestamp is > 60 minutes ago (75 mins ago)
    expired_utc = (datetime.now(timezone.utc) - timedelta(minutes=75)).isoformat().replace("+00:00", "Z")
    upd_res = client.put(
        f"/api/v1/cases/{case_id}/confirm-details",
        json={"incident_timestamp_utc": expired_utc, "incident_timestamp_confirmed": True},
        headers=headers,
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["data"]["golden_hour_active"] is False

    # 5. Verify Correct Time back to active (<60 mins ago, e.g. 15 mins ago) refreshes active state
    corrected_utc = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat().replace("+00:00", "Z")
    corr_res = client.put(
        f"/api/v1/cases/{case_id}/confirm-details",
        json={"incident_timestamp_utc": corrected_utc, "incident_timestamp_confirmed": True},
        headers=headers,
    )
    assert corr_res.status_code == 200
    assert corr_res.json()["data"]["golden_hour_active"] is True
    assert corr_res.json()["data"]["incident_timestamp_utc"] == corrected_utc

    # 6. Verify unconfirmed extracted timestamp stays unconfirmed until explicitly confirmed
    unconf_ts_res = client.post(
        "/api/v1/cases",
        json={
            "title": "Case With Unconfirmed Extracted Timestamp",
            "fraud_category": "UNAUTHORIZED_UPI_DEBIT",
            "fraud_description": "Testing unconfirmed extracted timestamp remains unconfirmed until user confirms.",
            "amount_lost": 500.0,
            "incident_timestamp_utc": corrected_utc,
            "incident_timestamp_confirmed": False,
        },
        headers=headers,
    )
    assert unconf_ts_res.status_code == 200, f"Create unconf_ts failed: {unconf_ts_res.text}"
    unconf_ts_case = unconf_ts_res.json()["data"]
    assert unconf_ts_case["incident_timestamp_utc"] == corrected_utc
    assert unconf_ts_case["incident_timestamp_confirmed"] is False

    # 7. Verify auth token persistence across AuthService reload
    from app.services.auth_service import AuthService
    reloaded_auth = AuthService()
    reloaded_user = reloaded_auth.get_current_user(token)
    assert reloaded_user is not None and reloaded_user.id == user_id

    # 4. Verify unconfirmed case does NOT invent a timestamp
    unconf_res = client.post(
        "/api/v1/cases",
        json={
            "title": "Case Without Extracted Timestamp",
            "fraud_category": "UNAUTHORIZED_UPI_DEBIT",
            "fraud_description": "Testing unconfirmed timestamp behavior without inventing current time.",
            "amount_lost": 5000.0,
        },
        headers=headers,
    )
    assert unconf_res.status_code == 200
    unconf_case = unconf_res.json()["data"]
    assert unconf_case["incident_timestamp_utc"] is None
    assert unconf_case["incident_timestamp_confirmed"] is False
    assert unconf_case["golden_hour_active"] is False
    print("  [PASS] UTC storage, remaining seconds, persistence, expired state, and no-invention verified.")

    print("\n" + "=" * 80)
    print("ALL R1 TESTS (R1.1, R1.2, R1.3, R1.4) PASSED!")
    print("=" * 80)


if __name__ == "__main__":
    run_r1_tests()
