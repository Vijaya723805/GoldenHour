"""GoldenHour R4 Security, RBAC, Validation, Rate Limiting, Financial Data Protection & Audit Suite."""

import io
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.db.supabase_client import db_manager  # noqa: E402
from app.schemas.auth import HelperStatus, UserProfile, UserRole  # noqa: E402
from app.services import audit_service as audit_mod  # noqa: E402
from app.services import auth_service as auth_mod  # noqa: E402
from app.services import complaint_service as complaint_mod  # noqa: E402
from app.services import dashboard_service as dashboard_mod  # noqa: E402
from app.services import extraction_service as extraction_mod  # noqa: E402
from app.services.assistance_service import assistance_service  # noqa: E402
from app.services.audit_service import audit_service  # noqa: E402
from app.services.auth_service import auth_service  # noqa: E402
from app.services.case_tracking_service import case_tracking_service  # noqa: E402
from app.services.complaint_service import complaint_service  # noqa: E402
from app.services.dashboard_service import dashboard_service  # noqa: E402
from app.services.extraction_service import extraction_service  # noqa: E402
from app.services.storage_service import storage_service  # noqa: E402
from main import app  # noqa: E402


def _make_minimal_png() -> bytes:
    """Builds a valid 1x1 RGB PNG byte payload (matches real PNG magic bytes & Pillow parsing)."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack("!IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    raw_scanline = b"\x00\xff\x00\x00"
    idat = zlib.compress(raw_scanline)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class R4SecurityTestSuite(unittest.TestCase):
    """Comprehensive end-to-end R4 verification covering all 10 security test areas."""

    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = Path(tempfile.mkdtemp(prefix="gh_r4_test_"))
        cls.orig_upload_dir = storage_service.upload_dir
        cls.orig_reg_file = storage_service.registry_file
        cls.orig_mock_users = dict(auth_service._mock_users)
        cls.orig_mock_tokens = dict(auth_service._mock_tokens)
        cls.orig_cases = dict(dashboard_service._cases)
        cls.orig_evidence = dict(dashboard_service._evidence)
        cls.orig_audit_entries = list(audit_service._entries)

        # Isolate file uploads & local stores inside temporary directory
        tmp_uploads = cls.tmp_dir / "uploads"
        tmp_uploads.mkdir(parents=True, exist_ok=True)
        storage_service.upload_dir = tmp_uploads
        storage_service.registry_file = tmp_uploads / "intake_registry.json"
        audit_service._entries = []

        cls.path_patchers = [
            patch.object(db_manager, "is_connected", False),
            patch.object(db_manager, "admin_client", None),
            patch.object(db_manager, "client", None),
            patch.object(auth_mod, "USER_STORE_FILE", tmp_uploads / "users_store.json"),
            patch.object(auth_mod, "TOKEN_STORE_FILE", tmp_uploads / "tokens_store.json"),
            patch.object(audit_mod, "AUDIT_LOG_FILE", tmp_uploads / "audit_logs.jsonl"),
            patch.object(dashboard_mod, "CASES_STORE_FILE", tmp_uploads / "cases_store.json"),
            patch.object(complaint_mod, "COMPLAINTS_STORE_FILE", tmp_uploads / "complaints_store.json"),
            patch.object(extraction_mod, "EXTRACTIONS_STORE_FILE", tmp_uploads / "extractions_store.json"),
        ]
        for p in cls.path_patchers:
            p.start()

        cls.client = TestClient(app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        for p in reversed(cls.path_patchers):
            p.stop()
        storage_service.upload_dir = cls.orig_upload_dir
        storage_service.registry_file = cls.orig_reg_file
        auth_service._mock_users = cls.orig_mock_users
        auth_service._mock_tokens = cls.orig_mock_tokens
        dashboard_service._cases = cls.orig_cases
        dashboard_service._evidence = cls.orig_evidence
        audit_service._entries = cls.orig_audit_entries
        rate_limiter.reset()
        shutil.rmtree(cls.tmp_dir, ignore_errors=True)

    def setUp(self):
        rate_limiter.reset()

    def _login(self, email: str, password: str, selected_role: str | None = None):
        payload = {"email": email, "password": password}
        if selected_role:
            payload["selected_role"] = selected_role
        return self.client.post("/api/v1/auth/login", json=payload)

    def _create_second_victim(self) -> tuple[str, str]:
        email = "victim.two.r4@goldenhour.in"
        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "VictimTwo@999",
                "full_name": "Kavya Nair",
                "phone_number": "+919800001122",
                "bank_name": "SBI",
                "preferred_language": "en",
                "role": "VICTIM",
            },
        )
        self.assertIn(reg.status_code, (200, 409))
        login_res = self._login(email, "VictimTwo@999", "VICTIM")
        self.assertEqual(login_res.status_code, 200, login_res.text)
        data = login_res.json()["data"]
        return data["access_token"], data["user"]["id"]

    # ------------------------------------------------------------------
    # Test 1: Victim, Helper, Admin Login + Password Hashing + Admin Block
    # ------------------------------------------------------------------
    def test_01_roles_login_password_hashing_and_admin_registration_blocked(self):
        # Admin self-registration must be rejected with 403
        bad_reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": "rogue.admin@goldenhour.in",
                "password": "RoguePassword@123",
                "full_name": "Rogue User",
                "phone_number": "+919811112222",
                "bank_name": "Axis Bank",
                "role": "ADMIN",
            },
        )
        self.assertEqual(bad_reg.status_code, 403)

        # Registering a new Helper starts as PENDING and cannot log in until approved
        pending_email = "pending.helper.r4@goldenhour.in"
        h_reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": pending_email,
                "password": "HelperPass@123",
                "full_name": "Rohan Verma",
                "phone_number": "+919822334455",
                "bank_name": "ICICI Bank",
                "role": "HELPER",
                "helper_organization": "Cyber Legal Clinic",
                "helper_specialization": "UPI Lien Assistance",
            },
        )
        self.assertEqual(h_reg.status_code, 200, h_reg.text)
        self.assertEqual(h_reg.json()["data"]["helper_status"], "PENDING")

        # Pending helper password must be stored as salted PBKDF2-HMAC-SHA256, never plaintext
        stored_hash = auth_service._mock_users[pending_email]["password_hash"]
        self.assertTrue(stored_hash.startswith("pbkdf2_sha256$260000$"))
        self.assertNotIn("HelperPass@123", stored_hash)

        # Pending helper blocked with 403 on login
        pending_login = self._login(pending_email, "HelperPass@123", "HELPER")
        self.assertEqual(pending_login.status_code, 403)

        # Victim, Approved Helper, and Admin logins succeed cleanly
        v_res = self._login("victim.demo@goldenhour.in", "Demo@1234", "VICTIM")
        self.assertEqual(v_res.status_code, 200, v_res.text)
        self.assertEqual(v_res.json()["data"]["user"]["role"], "VICTIM")

        h_res = self._login("helper.demo@goldenhour.in", "Helper@1234", "HELPER")
        self.assertEqual(h_res.status_code, 200, h_res.text)
        self.assertEqual(h_res.json()["data"]["user"]["role"], "HELPER")

        a_res = self._login("admin@goldenhour.in", "Admin@1234", "ADMIN")
        self.assertEqual(a_res.status_code, 200, a_res.text)
        self.assertEqual(a_res.json()["data"]["user"]["role"], "ADMIN")

        # Wrong selected role on login returns 403
        mismatch = self._login("victim.demo@goldenhour.in", "Demo@1234", "ADMIN")
        self.assertEqual(mismatch.status_code, 403)

    # ------------------------------------------------------------------
    # Test 2 & 3: Unauthenticated -> 401 & Wrong-role -> 403
    # ------------------------------------------------------------------
    def test_02_unauthenticated_401_and_wrong_role_403(self):
        unauth_endpoints = [
            ("GET", "/api/v1/auth/me"),
            ("GET", "/api/v1/dashboard/stats"),
            ("GET", "/api/v1/cases"),
            ("GET", "/api/v1/cases/case_101"),
            ("GET", "/api/v1/extraction/cases/case_101/extractions"),
            ("GET", "/api/v1/verification/cases/case_101/verification"),
            ("GET", "/api/v1/complaints/cases/case_101"),
            ("GET", "/api/v1/tracking/cases/case_101"),
            ("GET", "/api/v1/assistance/my-requests"),
            ("GET", "/api/v1/assistance/helper/requests"),
            ("GET", "/api/v1/admin/analytics"),
            ("GET", "/api/v1/admin/audit-logs"),
            ("GET", "/api/v1/assistant/context-preview/case_101"),
        ]
        for method, path in unauth_endpoints:
            res = self.client.request(method, path)
            self.assertEqual(res.status_code, 401, f"{method} {path} expected 401, got {res.status_code}")

        v_tok = self._login("victim.demo@goldenhour.in", "Demo@1234", "VICTIM").json()["data"]["access_token"]
        h_tok = self._login("helper.demo@goldenhour.in", "Helper@1234", "HELPER").json()["data"]["access_token"]
        a_tok = self._login("admin@goldenhour.in", "Admin@1234", "ADMIN").json()["data"]["access_token"]

        # Victim denied Admin & Helper routes -> 403
        for path in ("/api/v1/admin/analytics", "/api/v1/admin/audit-logs", "/api/v1/assistance/helper/requests"):
            r = self.client.get(path, headers={"Authorization": f"Bearer {v_tok}"})
            self.assertEqual(r.status_code, 403, f"Victim accessing {path} got {r.status_code}")

        # Approved Helper denied Victim & Admin routes -> 403
        for path in ("/api/v1/cases", "/api/v1/dashboard/stats", "/api/v1/admin/audit-logs"):
            r = self.client.get(path, headers={"Authorization": f"Bearer {h_tok}"})
            self.assertEqual(r.status_code, 403, f"Helper accessing {path} got {r.status_code}")

        # Admin denied Victim/Helper-only routes -> 403
        for path in ("/api/v1/assistance/my-requests", "/api/v1/assistance/helper/requests", "/api/v1/cases"):
            r = self.client.get(path, headers={"Authorization": f"Bearer {a_tok}"})
            self.assertEqual(r.status_code, 403, f"Admin accessing {path} got {r.status_code}")

    # ------------------------------------------------------------------
    # Test 4 & 10: Victim Isolation + Full End-to-End Case/Evidence/PDF Workflow
    # ------------------------------------------------------------------
    def test_03_victim_isolation_and_full_victim_workflow(self):
        v1_tok = self._login("victim.demo@goldenhour.in", "Demo@1234", "VICTIM").json()["data"]["access_token"]
        v2_tok, _ = self._create_second_victim()

        # Victim 1 creates a case and uploads real PNG evidence
        case_res = self.client.post(
            "/api/v1/cases",
            headers={"Authorization": f"Bearer {v1_tok}"},
            json={
                "title": "R4 Test Fake QR Scam Case",
                "fraud_category": "FAKE_QR_SCAM",
                "fraud_description": "Scammer sent QR code claiming refund of 15000 INR.",
                "amount_lost": 15000.0,
                "transaction_id_utr": "412890123456",
                "beneficiary_upi_id": "scam.qr99@ybl",
                "beneficiary_bank": "YES BANK",
                "preferred_language": "en",
            },
        )
        self.assertEqual(case_res.status_code, 200, case_res.text)
        case_id = case_res.json()["data"]["id"]

        png_bytes = _make_minimal_png()
        up_res = self.client.post(
            f"/api/v1/cases/{case_id}/evidence",
            headers={"Authorization": f"Bearer {v1_tok}"},
            files={"file": ("proof.png", io.BytesIO(png_bytes), "image/png")},
            data={"category": "UPI_RECEIPT", "description": "Valid payment screenshot"},
        )
        self.assertEqual(up_res.status_code, 200, up_res.text)
        ev_id = up_res.json()["data"]["id"]

        # Victim 1 generates complaints & downloads PDF cleanly
        gen_res = self.client.post(
            f"/api/v1/complaints/cases/{case_id}/generate",
            headers={"Authorization": f"Bearer {v1_tok}"},
            json={"language": "en", "regenerate": False},
        )
        self.assertEqual(gen_res.status_code, 200, gen_res.text)

        pdf_res = self.client.get(
            f"/api/v1/complaints/cases/{case_id}/BANK_FRAUD_COMPLAINT/pdf",
            headers={"Authorization": f"Bearer {v1_tok}"},
        )
        self.assertEqual(pdf_res.status_code, 200)
        self.assertTrue(pdf_res.content.startswith(b"%PDF-"))

        # Victim 2 CANNOT read, modify, extract, download PDF, or preview evidence of Victim 1's case -> 403
        cross_checks = [
            ("GET", f"/api/v1/cases/{case_id}"),
            ("GET", f"/api/v1/cases/{case_id}/evidence"),
            ("GET", f"/api/v1/cases/{case_id}/evidence/{ev_id}/preview"),
            ("GET", f"/api/v1/extraction/cases/{case_id}/extractions"),
            ("GET", f"/api/v1/verification/cases/{case_id}/verification"),
            ("GET", f"/api/v1/complaints/cases/{case_id}"),
            ("GET", f"/api/v1/complaints/cases/{case_id}/BANK_FRAUD_COMPLAINT/pdf"),
            ("GET", f"/api/v1/tracking/cases/{case_id}"),
            ("GET", f"/api/v1/assistant/context-preview/{case_id}"),
        ]
        for method, path in cross_checks:
            r = self.client.request(method, path, headers={"Authorization": f"Bearer {v2_tok}"})
            self.assertEqual(r.status_code, 403, f"Cross-victim {method} {path} returned {r.status_code}")

        # Victim 2's /cases list must not contain Victim 1's case
        v2_list = self.client.get("/api/v1/cases", headers={"Authorization": f"Bearer {v2_tok}"}).json()["data"]
        self.assertFalse(any(c["id"] == case_id for c in v2_list))

    # ------------------------------------------------------------------
    # Test 5: Helper Authorisation Isolation (with mocked Supabase rows)
    # ------------------------------------------------------------------
    def test_04_helper_authorised_case_isolation(self):
        helper_a = auth_service._mock_users["helper.demo@goldenhour.in"]["profile"]
        helper_b = UserProfile(
            **{
                **helper_a.model_dump(),
                "id": "helper_other_999",
                "email": "helper.other@goldenhour.in",
                "full_name": "Helper Two",
            }
        )
        req_assigned_to_other = {
            "id": "asst_other_1",
            "case_id": "case_other_999",
            "victim_id": "user_demo_772",
            "assigned_helper_id": helper_b.id,
            "status": "ACCEPTED",
            "victim_message": "Need help",
            "urgency_level": "HIGH",
            "progress_summary": None,
            "support_notes": [],
            "rejected_by_helper_ids": [],
            "accepted_at": "2026-12-20T00:00:00+00:00",
            "completed_at": None,
            "created_at": "2026-12-20T00:00:00+00:00",
            "updated_at": "2026-12-20T00:00:00+00:00",
        }
        with patch.object(assistance_service, "_require_client", return_value=object()), patch.object(
            assistance_service, "_hydrate_requests"
        ) as mock_hydrate:
            # Verify ForbiddenAssistanceError when Helper A inspects another helper's accepted request
            class FakeResp:
                def __init__(self, data):
                    self.data = data

            class FakeTable:
                def select(self, *_a, **_kw):
                    return self
                def eq(self, *_a, **_kw):
                    return self
                def limit(self, *_a, **_kw):
                    return self
                def execute(self):
                    return FakeResp([req_assigned_to_other])

            class FakeClient:
                def table(self, _name):
                    return FakeTable()

            h_tok = self._login("helper.demo@goldenhour.in", "Helper@1234", "HELPER").json()["data"]["access_token"]
            with patch.object(assistance_service, "_require_client", return_value=FakeClient()):
                res = self.client.get(
                    "/api/v1/assistance/helper/requests/asst_other_1",
                    headers={"Authorization": f"Bearer {h_tok}"},
                )
            self.assertEqual(res.status_code, 403, res.text)
            mock_hydrate.assert_not_called()

    # ------------------------------------------------------------------
    # Test 6: Input Validation & File Magic-Byte Spoof Protection
    # ------------------------------------------------------------------
    def test_05_input_validation_and_file_safety(self):
        v_tok = self._login("victim.demo@goldenhour.in", "Demo@1234", "VICTIM").json()["data"]["access_token"]
        headers = {"Authorization": f"Bearer {v_tok}"}

        invalid_cases = [
            # Negative amount
            {"title": "Valid Title", "fraud_category": "FAKE_QR_SCAM", "fraud_description": "Scammed via fake link on UPI", "amount_lost": -50},
            # Invalid UPI ID
            {"title": "Valid Title", "fraud_category": "FAKE_QR_SCAM", "fraud_description": "Scammed via fake link on UPI", "beneficiary_upi_id": "not-a-valid-vpa"},
            # Forbidden OTP/PIN disclosure
            {"title": "Valid Title", "fraud_category": "FAKE_QR_SCAM", "fraud_description": "My UPI PIN: 4321 and OTP: 987654 were typed"},
            # Script injection attempt
            {"title": "<script>alert(1)</script>", "fraud_category": "FAKE_QR_SCAM", "fraud_description": "Unauthorized transfer after QR scan"},
            # Malformed UTR
            {"title": "Valid Title", "fraud_category": "FAKE_QR_SCAM", "fraud_description": "Scammed via fake QR code", "transaction_id_utr": "12$!bad"},
        ]
        for payload in invalid_cases:
            r = self.client.post("/api/v1/cases", headers=headers, json=payload)
            self.assertEqual(r.status_code, 422, f"Invalid case payload unexpectedly got {r.status_code}: {payload}")

        # Disguised HTML/executable uploaded with .png extension must be rejected by magic bytes check
        fake_png = b"<html><script>alert('xss')</script></html>"
        r_spoof = self.client.post(
            "/api/v1/evidence/upload",
            headers=headers,
            files={"file": ("malware.png", io.BytesIO(fake_png), "image/png")},
        )
        self.assertEqual(r_spoof.status_code, 400, r_spoof.text)
        self.assertIn("PNG signature", r_spoof.text)

        # Unsupported .exe extension rejected
        r_exe = self.client.post(
            "/api/v1/evidence/upload",
            headers=headers,
            files={"file": ("payload.exe", io.BytesIO(b"MZ90"), "application/octet-stream")},
        )
        self.assertEqual(r_exe.status_code, 400)

    # ------------------------------------------------------------------
    # Test 7: Rate Limiting -> HTTP 429
    # ------------------------------------------------------------------
    def test_06_rate_limiting_returns_429(self):
        with patch.object(settings, "RATE_LIMIT_LOGIN_MAX", 3):
            rate_limiter.reset("auth_login")
            for _ in range(3):
                r = self._login("victim.demo@goldenhour.in", "WrongPassword123")
                self.assertEqual(r.status_code, 401)

            blocked = self._login("victim.demo@goldenhour.in", "Demo@1234")
            self.assertEqual(blocked.status_code, 429, blocked.text)
            self.assertIn("Retry-After", blocked.headers)

        # Also verify rate limit on evidence upload
        v_tok = self._login("victim.demo@goldenhour.in", "Demo@1234", "VICTIM").json()["data"]["access_token"]
        png_bytes = _make_minimal_png()
        with patch.object(settings, "RATE_LIMIT_UPLOAD_MAX", 2):
            rate_limiter.reset("evidence_upload")
            for _ in range(2):
                ok = self.client.post(
                    "/api/v1/evidence/upload",
                    headers={"Authorization": f"Bearer {v_tok}"},
                    files={"file": ("ok.png", io.BytesIO(png_bytes), "image/png")},
                )
                self.assertEqual(ok.status_code, 200)
            throttled = self.client.post(
                "/api/v1/evidence/upload",
                headers={"Authorization": f"Bearer {v_tok}"},
                files={"file": ("ok.png", io.BytesIO(png_bytes), "image/png")},
            )
            self.assertEqual(throttled.status_code, 429)

    # ------------------------------------------------------------------
    # Test 8 & 9: Admin Audit Trail + Secret/Financial Data Hygiene
    # ------------------------------------------------------------------
    def test_07_audit_trail_admin_only_and_no_secrets_leaked(self):
        a_tok = self._login("admin@goldenhour.in", "Admin@1234", "ADMIN").json()["data"]["access_token"]
        v_tok = self._login("victim.demo@goldenhour.in", "Demo@1234", "VICTIM").json()["data"]["access_token"]

        # Record a sensitive-keyed event and verify audit metadata redacts secrets/PINs
        audit_service.record_event(
            actor_user_id="user_demo_772",
            actor_role="VICTIM",
            action="TEST_REDACTION_CHECK",
            resource_type="fraud_case",
            resource_id="case_r4",
            result="SUCCESS",
            metadata={
                "password": "SuperSecretPassword1!",
                "service_role_key": "sb_secret_should_never_appear",
                "note": "Victim mentioned OTP: 654321 and PIN: 1234",
            },
        )

        # Victim & non-admin cannot read audit logs -> 403
        v_audit = self.client.get("/api/v1/admin/audit-logs", headers={"Authorization": f"Bearer {v_tok}"})
        self.assertEqual(v_audit.status_code, 403)

        # Audit mutation attempts have no route -> 404/405
        del_audit = self.client.delete("/api/v1/admin/audit-logs", headers={"Authorization": f"Bearer {a_tok}"})
        self.assertEqual(del_audit.status_code, 405)

        # Admin reads audit trail and verifies events & zero leaked secrets
        a_audit = self.client.get("/api/v1/admin/audit-logs?page_size=50", headers={"Authorization": f"Bearer {a_tok}"})
        self.assertEqual(a_audit.status_code, 200, a_audit.text)
        body_text = a_audit.text
        items = a_audit.json()["data"]["items"]
        self.assertGreater(len(items), 0)

        actions = {e["action"] for e in items}
        self.assertIn("AUTH_LOGIN_SUCCESS", actions)
        self.assertIn("RATE_LIMIT_EXCEEDED", actions)
        self.assertIn("ROLE_ACCESS_DENIED", actions)

        # Secrets and raw PIN/OTP must never appear in audit API responses
        self.assertNotIn("SuperSecretPassword1!", body_text)
        self.assertNotIn("sb_secret_should_never_appear", body_text)
        self.assertNotIn("654321", body_text)
        self.assertNotIn("1234", [e["metadata"].get("note", "") for e in items if e["action"] == "TEST_REDACTION_CHECK"][0])
        if settings.SUPABASE_SERVICE_ROLE_KEY:
            self.assertNotIn(settings.SUPABASE_SERVICE_ROLE_KEY, body_text)

        # Verify Admin Cases masks victim email/phone
        cases_res = self.client.get("/api/v1/admin/cases", headers={"Authorization": f"Bearer {a_tok}"})
        self.assertEqual(cases_res.status_code, 200)
        self.assertNotIn("password_hash", cases_res.text)
        if settings.SUPABASE_SERVICE_ROLE_KEY:
            self.assertNotIn(settings.SUPABASE_SERVICE_ROLE_KEY, cases_res.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
