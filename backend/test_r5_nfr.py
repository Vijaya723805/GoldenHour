"""GoldenHour R5 & NFR Test Suite:
- AI Extraction Performance (<5s)
- Trilingual Complaints, PDF & AI Assistant (en, te, hi)
- Language Preference Persistence & R3 Analytics
- Complete Victim End-to-End Workflow Integration
"""

import io
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.core.rate_limit import rate_limiter  # noqa: E402
from app.db.supabase_client import db_manager  # noqa: E402
from app.services import audit_service as audit_mod  # noqa: E402
from app.services import auth_service as auth_mod  # noqa: E402
from app.services import case_tracking_service as tracking_mod  # noqa: E402
from app.services import complaint_service as complaint_mod  # noqa: E402
from app.services import dashboard_service as dashboard_mod  # noqa: E402
from app.services import extraction_service as extraction_mod  # noqa: E402
from app.services import r3_service as r3_mod  # noqa: E402
from app.services import reminder_service as reminder_mod  # noqa: E402
from app.services.audit_service import audit_service  # noqa: E402
from app.services.auth_service import auth_service  # noqa: E402
from app.services.case_tracking_service import case_tracking_service  # noqa: E402
from app.services.claude_service import claude_service  # noqa: E402
from app.services.complaint_service import complaint_service  # noqa: E402
from app.services.dashboard_service import dashboard_service  # noqa: E402
from app.services.extraction_service import extraction_service  # noqa: E402
from app.services.r3_service import r3_service  # noqa: E402
from app.services.reminder_service import reminder_service  # noqa: E402
from app.services.storage_service import storage_service  # noqa: E402
from main import app  # noqa: E402


class R5NfrTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = Path(tempfile.mkdtemp(prefix="gh_r5_nfr_"))
        tmp_uploads = cls.tmp_dir / "uploads"
        tmp_uploads.mkdir(parents=True, exist_ok=True)

        cls.orig_state = {
            "upload_dir": storage_service.upload_dir,
            "reg_file": storage_service.registry_file,
            "mock_users": dict(auth_service._mock_users),
            "mock_tokens": dict(auth_service._mock_tokens),
            "cases": dict(dashboard_service._cases),
            "evidence": dict(dashboard_service._evidence),
            "tracking": dict(case_tracking_service._tracking_store),
            "audit": list(audit_service._entries),
            "bundles": dict(complaint_service._bundles),
            "extractions": dict(extraction_service._extractions),
            "reminders": dict(reminder_service._reminders_by_case),
            "clusters": list(r3_service._clusters),
            "alerts": list(r3_service._alerts),
        }

        storage_service.upload_dir = tmp_uploads
        storage_service.registry_file = tmp_uploads / "intake_registry.json"
        audit_service._entries = []

        cls.patchers = [
            patch.object(db_manager, "is_connected", False),
            patch.object(db_manager, "admin_client", None),
            patch.object(db_manager, "client", None),
            patch.object(auth_mod, "USER_STORE_FILE", tmp_uploads / "users_store.json"),
            patch.object(auth_mod, "TOKEN_STORE_FILE", tmp_uploads / "tokens_store.json"),
            patch.object(audit_mod, "AUDIT_LOG_FILE", tmp_uploads / "audit_logs.jsonl"),
            patch.object(dashboard_mod, "CASES_STORE_FILE", tmp_uploads / "cases_store.json"),
            patch.object(tracking_mod, "TRACKING_STORE_FILE", tmp_uploads / "tracking_store.json"),
            patch.object(complaint_mod, "COMPLAINTS_STORE_FILE", tmp_uploads / "complaints_store.json"),
            patch.object(extraction_mod, "EXTRACTIONS_STORE_FILE", tmp_uploads / "extractions_store.json"),
            patch.object(reminder_mod, "REMINDERS_STORE_FILE", tmp_uploads / "reminders_store.json"),
            patch.object(r3_mod, "R3_STORE_FILE", tmp_uploads / "r3_store.json"),
        ]
        for p in cls.patchers:
            p.start()

        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        for p in reversed(cls.patchers):
            p.stop()
        storage_service.upload_dir = cls.orig_state["upload_dir"]
        storage_service.registry_file = cls.orig_state["reg_file"]
        auth_service._mock_users = cls.orig_state["mock_users"]
        auth_service._mock_tokens = cls.orig_state["mock_tokens"]
        dashboard_service._cases = cls.orig_state["cases"]
        dashboard_service._evidence = cls.orig_state["evidence"]
        case_tracking_service._tracking_store = cls.orig_state["tracking"]
        audit_service._entries = cls.orig_state["audit"]
        complaint_service._bundles = cls.orig_state["bundles"]
        extraction_service._extractions = cls.orig_state["extractions"]
        reminder_service._reminders_by_case = cls.orig_state["reminders"]
        r3_service._clusters = cls.orig_state["clusters"]
        r3_service._alerts = cls.orig_state["alerts"]
        rate_limiter.reset()
        shutil.rmtree(cls.tmp_dir, ignore_errors=True)

    def setUp(self):
        rate_limiter.reset()

    def _login(self, email: str, password: str, role: str):
        r = self.client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password, "selected_role": role},
        )
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["data"]["access_token"], r.json()["data"]["user"]

    # ------------------------------------------------------------------
    # 1. Real AI Extraction Performance Benchmark (< 5.0 seconds)
    # ------------------------------------------------------------------
    def test_01_extraction_performance_under_5_seconds(self):
        demo_dir = BACKEND_DIR.parent / "demo_evidence"
        samples = sorted(demo_dir.glob("*.png"))[:2]
        self.assertGreaterEqual(len(samples), 1, "Demo evidence PNG screenshots must exist")

        # Warm RapidOCR model once (reflects live running backend state)
        _ = extraction_service.extract_evidence(
            case_id="warm_case",
            evidence_id="warm_ev",
            file_path=str(samples[0]),
            file_name=samples[0].name,
        )

        timings = []
        for idx, img_path in enumerate(samples):
            t0 = time.perf_counter()
            ext = extraction_service.extract_evidence(
                case_id="perf_case",
                evidence_id=f"perf_ev_{idx}",
                file_path=str(img_path),
                file_name=img_path.name,
            )
            elapsed = time.perf_counter() - t0
            timings.append(elapsed)
            self.assertLess(elapsed, 5.0, f"{img_path.name} exceeded 5s extraction SLA ({elapsed:.2f}s)")
            self.assertTrue(ext.raw_ocr_text or ext.visual_analysis_summary)

        # Multi-screenshot parallel intake check (< 5.0s)
        intake_items = [
            {
                "evidence_id": f"intake_{i}",
                "original_filename": p.name,
                "local_path": str(p),
                "content_type": "image/png",
                "file_size": p.stat().st_size,
            }
            for i, p in enumerate(samples)
        ]
        t_intake_0 = time.perf_counter()
        intake_res = claude_service.analyze_intake_screenshots(intake_items)
        intake_sec = time.perf_counter() - t_intake_0
        self.assertIn("extraction_duration_ms", intake_res["debug_diagnostics"])
        self.assertLess(intake_sec, 5.0, f"Multi-file intake took {intake_sec:.2f}s")

    # ------------------------------------------------------------------
    # 2. Trilingual Assistant, Complaints & PDF Generation (en, te, hi)
    # ------------------------------------------------------------------
    def test_02_multilingual_assistant_and_pdf_generation(self):
        v_tok, _ = self._login("victim.demo@goldenhour.in", "Demo@1234", "VICTIM")
        hdr = {"Authorization": f"Bearer {v_tok}"}

        for lang, question in [
            ("en", "How do I call 1930 after a UPI scam?"),
            ("te", "UPI మోసం తర్వాత 1930 కు ఎలా కాల్ చేయాలి?"),
            ("hi", "UPI धोखाधड़ी के बाद 1930 पर कैसे कॉल करें?"),
        ]:
            chat_r = self.client.post(
                "/api/v1/assistant/chat",
                headers=hdr,
                json={"message": question, "language": lang, "senior_mode": True},
            )
            self.assertEqual(chat_r.status_code, 200, chat_r.text)
            reply = chat_r.json()["data"]["reply"]
            self.assertTrue(len(reply) > 20)

            gen_r = self.client.post(
                "/api/v1/complaints/cases/case_101/generate",
                headers=hdr,
                json={"language": lang, "regenerate": True},
            )
            self.assertEqual(gen_r.status_code, 200, gen_r.text)
            docs = gen_r.json()["data"]["documents"]
            self.assertGreaterEqual(len(docs), 5)

            pdf_r = self.client.get(
                f"/api/v1/complaints/cases/case_101/HELPLINE_1930_SCRIPT/pdf?language={lang}",
                headers=hdr,
            )
            self.assertEqual(pdf_r.status_code, 200)
            self.assertTrue(pdf_r.content.startswith(b"%PDF-"))

    # ------------------------------------------------------------------
    # 3. Language Persistence Across Profile, Login & R3 / Admin Flows
    # ------------------------------------------------------------------
    def test_03_language_persistence_and_r3_admin_flows(self):
        email = "r5.lang.victim@goldenhour.in"
        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "LangUser@2026",
                "full_name": "Sita Devi",
                "phone_number": "+919848011223",
                "bank_name": "SBI",
                "preferred_language": "te",
                "role": "VICTIM",
            },
        )
        self.assertEqual(reg.status_code, 200, reg.text)
        self.assertEqual(reg.json()["data"]["preferred_language"], "te")

        tok, prof = self._login(email, "LangUser@2026", "VICTIM")
        self.assertEqual(prof["preferred_language"], "te")
        hdr = {"Authorization": f"Bearer {tok}"}

        upd = self.client.put(
            "/api/v1/auth/profile",
            headers=hdr,
            json={"preferred_language": "hi"},
        )
        self.assertEqual(upd.status_code, 200, upd.text)
        self.assertEqual(upd.json()["data"]["preferred_language"], "hi")

        # Re-login preserves preferred_language = "hi"
        tok2, prof2 = self._login(email, "LangUser@2026", "VICTIM")
        self.assertEqual(prof2["preferred_language"], "hi")

        # Admin R3 seeding, analytics, cases, helpers, health
        a_tok, _ = self._login("admin@goldenhour.in", "Admin@1234", "ADMIN")
        a_hdr = {"Authorization": f"Bearer {a_tok}"}
        self.assertEqual(self.client.post("/api/v1/r3/seed-sample-cases", headers=a_hdr).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/r3/insights", headers=a_hdr).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/admin/analytics", headers=a_hdr).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/admin/cases", headers=a_hdr).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/admin/helpers", headers=a_hdr).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/r3/check-upi?upi_id=rewards.claim77@ybl", headers={"Authorization": f"Bearer {tok2}"}).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/r3/alerts", headers={"Authorization": f"Bearer {tok2}"}).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/health").status_code, 200)

    # ------------------------------------------------------------------
    # 4. Complete Main Victim End-to-End Integration Workflow
    # ------------------------------------------------------------------
    def test_04_complete_victim_e2e_workflow(self):
        v_tok, _ = self._login("victim.demo@goldenhour.in", "Demo@1234", "VICTIM")
        hdr = {"Authorization": f"Bearer {v_tok}"}

        demo_png = (BACKEND_DIR.parent / "demo_evidence" / "1_upi_transaction_receipt.png").read_bytes()

        # Step 1: Intake upload + AI screenshot analysis
        intake_res = self.client.post(
            "/api/v1/evidence/analyze-intake",
            headers=hdr,
            files=[("files", ("receipt.png", io.BytesIO(demo_png), "image/png"))],
        )
        self.assertEqual(intake_res.status_code, 200, intake_res.text)
        intake_data = intake_res.json()["data"]
        ev_ids = [it["evidence_id"] for it in intake_data["uploaded_evidence"]]

        # Step 2: Create fraud case + confirm details + run verification
        case_res = self.client.post(
            "/api/v1/cases",
            headers=hdr,
            json={
                "title": "R5 E2E PhonePe Scam Report",
                "fraud_category": "PHISHING_PAYMENT_LINK",
                "fraud_description": "Fraudulent debit via malicious electricity bill payment link.",
                "amount_lost": 24500.0,
                "transaction_id_utr": intake_data.get("transaction_id_utr") or "412890563412",
                "beneficiary_upi_id": intake_data.get("beneficiary_upi_id") or "rewards.claim77@ybl",
                "beneficiary_bank": "YES BANK",
                "transaction_date": "2026-12-20",
                "transaction_time": "10:15 AM",
                "incident_timestamp_confirmed": True,
                "extraction_confirmed": True,
                "preferred_language": "en",
                "evidence_ids": ev_ids,
            },
        )
        self.assertEqual(case_res.status_code, 200, case_res.text)
        cid = case_res.json()["data"]["id"]

        conf_r = self.client.put(
            f"/api/v1/cases/{cid}/confirm-details",
            headers=hdr,
            json={"amount_lost": 24500.0, "extraction_confirmed": True},
        )
        self.assertEqual(conf_r.status_code, 200)

        ver_r = self.client.post(f"/api/v1/verification/cases/{cid}/verify", headers=hdr)
        self.assertEqual(ver_r.status_code, 200)
        ver_conf = self.client.post(
            f"/api/v1/verification/cases/{cid}/verification/confirm",
            headers=hdr,
            json={"is_confirmed": True, "user_corrections": {}, "citizen_notes": "Confirmed E2E"},
        )
        self.assertEqual(ver_conf.status_code, 200)

        # Step 3: Generate complaint pack & stream PDF
        comp_r = self.client.post(
            f"/api/v1/complaints/cases/{cid}/generate",
            headers=hdr,
            json={"language": "te", "regenerate": True},
        )
        self.assertEqual(comp_r.status_code, 200)
        pdf_r = self.client.get(
            f"/api/v1/complaints/cases/{cid}/BANK_FREEZE_REQUEST/pdf?language=te",
            headers=hdr,
        )
        self.assertEqual(pdf_r.status_code, 200)
        self.assertTrue(pdf_r.content.startswith(b"%PDF-"))

        # Step 4: Module 7 Tracking, Checklist, Reference Numbers, Bank Email Draft & Notes
        tr_r = self.client.get(f"/api/v1/tracking/cases/{cid}", headers=hdr)
        self.assertEqual(tr_r.status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/tracking/cases/{cid}/dashboard", headers=hdr).status_code, 200)
        self.assertEqual(
            self.client.post(
                f"/api/v1/tracking/cases/{cid}/checklist/chk_10m_1930/toggle",
                headers=hdr,
                json={"is_completed": True},
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.put(
                f"/api/v1/tracking/cases/{cid}/reference-numbers",
                headers=hdr,
                json={"ncrp_token": "NCRP-2026-9911", "confirm_ncrp_submitted": True},
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                f"/api/v1/tracking/cases/{cid}/notes",
                headers=hdr,
                json={"note_text": "Spoke with 1930 operator.", "category": "1930 Call"},
            ).status_code,
            200,
        )
        self.assertEqual(self.client.get(f"/api/v1/tracking/cases/{cid}/bank-email-draft", headers=hdr).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/tracking/cases/{cid}/reminders", headers=hdr).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/tracking/official-links").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/emergency/instructions").status_code, 200)

        # Step 5: Verify Admin audit log records this workflow cleanly
        a_tok, _ = self._login("admin@goldenhour.in", "Admin@1234", "ADMIN")
        audit_r = self.client.get("/api/v1/admin/audit-logs?page_size=50", headers={"Authorization": f"Bearer {a_tok}"})
        self.assertEqual(audit_r.status_code, 200)
        actions = {e["action"] for e in audit_r.json()["data"]["items"]}
        self.assertIn("CASE_CREATED", actions)
        self.assertIn("COMPLAINT_PDF_DOWNLOADED", actions)


if __name__ == "__main__":
    unittest.main(verbosity=2)
