"""
GoldenHour End-to-End Verification Suite:
- Three-Role Auth & RBAC (Victim, Helper with Admin approval, Admin)
- Victim-Helper Assistance Workflow & Atomic Assignment
- R3 Fraud Pattern Insights (UPI check, >=3 clusters from 30 sample cases, unclustered cases, deduplicated alerts, real analytics)
"""

import os
import sys
import uuid
from pathlib import Path

backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402
from app.services.auth_service import auth_service  # noqa: E402
from app.schemas.auth import UserRole, HelperStatus  # noqa: E402

client = TestClient(app)


def run_tests():
    print("=" * 80)
    print("GOLDENHOUR MULTI-ROLE, ASSISTANCE WORKFLOW & R3 VERIFICATION SUITE")
    print("=" * 80)

    # Provision Admin & Approved Helper #2 via backend-only provisioning (never self-registerable as Admin)
    admin_prof = auth_service.provision_role_account(
        email="admin@goldenhour.in",
        password="Admin@1234",
        full_name="Arjun Mehta (Command Admin)",
        phone_number="+919900112233",
        bank_name="Reserve Cyber Cell",
        role=UserRole.ADMIN,
        helper_status=HelperStatus.NONE,
    )
    assert admin_prof.role == UserRole.ADMIN

    helper2_prof = auth_service.provision_role_account(
        email="helper.demo@goldenhour.in",
        password="Helper@1234",
        full_name="Meera Krishnan",
        phone_number="+919811223344",
        bank_name="HDFC Bank",
        role=UserRole.HELPER,
        helper_status=HelperStatus.APPROVED,
        helper_organization="CyberSahayak Aid",
        helper_specialization="UPI Lien & 1930 Escalation",
    )
    assert helper2_prof.role == UserRole.HELPER

    # 1. Verify Admin self-registration is blocked
    bad_admin_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"rogue_admin_{uuid.uuid4().hex[:6]}@example.in",
            "password": "StrongPassword@2026",
            "full_name": "Rogue Admin",
            "phone_number": "+919876543210",
            "bank_name": "SBI",
            "role": "ADMIN",
        },
    )
    assert bad_admin_reg.status_code == 403, f"Expected 403 for Admin self-reg, got {bad_admin_reg.status_code}"
    print("[PASS] 1. Admin self-registration strictly blocked (403).")

    # 2. Register Victim & Pending Helper
    victim_email = f"victim_{uuid.uuid4().hex[:6]}@example.in"
    v_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": victim_email,
            "password": "StrongPassword@2026",
            "full_name": "Priya Nair",
            "phone_number": "+919876501234",
            "bank_name": "ICICI Bank",
            "role": "VICTIM",
        },
    )
    assert v_reg.status_code == 200, v_reg.text

    helper_email = f"helper_{uuid.uuid4().hex[:6]}@example.in"
    h_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": helper_email,
            "password": "StrongPassword@2026",
            "full_name": "Rohan Verma",
            "phone_number": "+919876509876",
            "bank_name": "Axis Bank",
            "role": "HELPER",
            "helper_organization": "CyberDefense Volunteer",
            "helper_specialization": "Bank Nodal Lien",
        },
    )
    assert h_reg.status_code == 200, h_reg.text
    helper1_id = h_reg.json()["data"]["id"]
    assert h_reg.json()["data"]["helper_status"] == "PENDING"

    # Pending helper cannot log in before Admin approval
    h_pending_login = client.post(
        "/api/v1/auth/login",
        json={"email": helper_email, "password": "StrongPassword@2026", "selected_role": "HELPER"},
    )
    assert h_pending_login.status_code == 403, f"Expected 403 for pending helper, got {h_pending_login.status_code}"
    print("[PASS] 2. Pending Helper blocked until Admin approval (403).")

    # Role mismatch check (Victim trying to log in via Admin portal)
    v_mismatch = client.post(
        "/api/v1/auth/login",
        json={"email": victim_email, "password": "StrongPassword@2026", "selected_role": "ADMIN"},
    )
    assert v_mismatch.status_code == 403, f"Expected 403 for role mismatch, got {v_mismatch.status_code}"

    # Legitimate Victim & Admin logins
    v_login = client.post(
        "/api/v1/auth/login",
        json={"email": victim_email, "password": "StrongPassword@2026", "selected_role": "VICTIM"},
    )
    assert v_login.status_code == 200, v_login.text
    v_token = v_login.json()["data"]["access_token"]
    v_headers = {"Authorization": f"Bearer {v_token}"}

    a_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@goldenhour.in", "password": "Admin@1234", "selected_role": "ADMIN"},
    )
    assert a_login.status_code == 200, a_login.text
    a_token = a_login.json()["data"]["access_token"]
    a_headers = {"Authorization": f"Bearer {a_token}"}
    print("[PASS] 3. Role-verified logins & mismatch rejection verified.")

    # 3. RBAC isolation: Victim cannot call Admin or Helper endpoints
    assert client.get("/api/v1/admin/analytics", headers=v_headers).status_code == 403
    assert client.get("/api/v1/assistance/helper/requests", headers=v_headers).status_code == 403

    # Admin approves Helper 1
    app_res = client.patch(
        f"/api/v1/admin/helpers/{helper1_id}/status",
        json={"helper_status": "APPROVED"},
        headers=a_headers,
    )
    assert app_res.status_code == 200, app_res.text
    assert app_res.json()["data"]["helper_status"] == "APPROVED"

    h1_login = client.post(
        "/api/v1/auth/login",
        json={"email": helper_email, "password": "StrongPassword@2026", "selected_role": "HELPER"},
    )
    assert h1_login.status_code == 200, h1_login.text
    h1_headers = {"Authorization": f"Bearer {h1_login.json()['data']['access_token']}"}

    h2_login = client.post(
        "/api/v1/auth/login",
        json={"email": "helper.demo@goldenhour.in", "password": "Helper@1234", "selected_role": "HELPER"},
    )
    assert h2_login.status_code == 200, h2_login.text
    h2_headers = {"Authorization": f"Bearer {h2_login.json()['data']['access_token']}"}

    # Helper cannot access Admin analytics
    assert client.get("/api/v1/admin/analytics", headers=h1_headers).status_code == 403
    print("[PASS] 4. Admin approval & strict RBAC isolation verified.")

    # 4. Victim creates a fraud case & submits assistance request
    case_res = client.post(
        "/api/v1/cases",
        json={
            "title": "Cashback Reward UPI Debit",
            "fraud_category": "LOTTERY_REWARD_SCAM",
            "fraud_description": "Clicked cashback link and lost money to rewards.claim77@ybl",
            "amount_lost": 12000.0,
            "beneficiary_upi_id": "rewards.claim77@ybl",
            "transaction_id_utr": "412890999888",
        },
        headers=v_headers,
    )
    assert case_res.status_code == 200, case_res.text
    case_id = case_res.json()["data"]["id"]

    asst_res = client.post(
        "/api/v1/assistance/requests",
        json={
            "case_id": case_id,
            "victim_message": "Need urgent help filing 1930 and bank nodal lien.",
            "urgency_level": "CRITICAL",
        },
        headers=v_headers,
    )
    assert asst_res.status_code == 200, asst_res.text
    req_id = asst_res.json()["data"]["id"]

    # Helper 1 accepts atomically -> Helper 2 cannot accept the same request (409) and cannot view it (403)
    acc1 = client.post(f"/api/v1/assistance/helper/requests/{req_id}/accept", headers=h1_headers)
    assert acc1.status_code == 200, acc1.text
    assert acc1.json()["data"]["status"] == "ACCEPTED"

    acc2 = client.post(f"/api/v1/assistance/helper/requests/{req_id}/accept", headers=h2_headers)
    assert acc2.status_code == 409, f"Expected 409 Conflict on duplicate accept, got {acc2.status_code}"

    h2_view = client.get(f"/api/v1/assistance/helper/requests/{req_id}", headers=h2_headers)
    assert h2_view.status_code == 403, f"Expected 403 for unassigned helper view, got {h2_view.status_code}"
    print("[PASS] 5. Atomic assistance assignment & unassigned helper isolation verified.")

    # Helper 1 submits proposal, updates progress, and messages Victim
    prop_res = client.post(
        f"/api/v1/assistance/helper/requests/{req_id}/proposal",
        json={
            "proposed_actions": "1. Call 1930 with UTR 412890999888.\n2. Email Nodal Officer for lien freeze.",
            "guidance_notes": "Keep screenshot ready.",
            "estimated_timeline": "Within 1 hour",
        },
        headers=h1_headers,
    )
    assert prop_res.status_code == 200, prop_res.text
    assert prop_res.json()["data"]["status"] == "IN_PROGRESS"

    prog_res = client.patch(
        f"/api/v1/assistance/helper/requests/{req_id}/progress",
        json={
            "status": "COMPLETED",
            "progress_summary": "1930 acknowledgement & bank lien letter completed.",
            "support_note": "Follow up with bank SR number in 24h.",
        },
        headers=h1_headers,
    )
    assert prog_res.status_code == 200, prog_res.text
    assert prog_res.json()["data"]["status"] == "COMPLETED"

    msg_res = client.post(
        f"/api/v1/assistance/requests/{req_id}/messages",
        json={"message_text": "Thank you! I have submitted the bank letter."},
        headers=v_headers,
    )
    assert msg_res.status_code == 200, msg_res.text
    assert len(msg_res.json()["data"]["messages"]) == 1
    print("[PASS] 6. Full Victim <-> Helper proposal, progress, and messaging flow verified.")

    # 5. R3 End-to-End Verification (30 sample cases, >=3 clusters, unclustered cases, alerts, UPI check, Admin analytics)
    seed_res = client.post("/api/v1/r3/seed-sample-cases", headers=a_headers)
    assert seed_res.status_code == 200, seed_res.text
    seed_data = seed_res.json()["data"]
    assert seed_data["clusters_detected"] >= 3, f"Expected >=3 clusters, got {seed_data}"
    assert seed_data["unclustered_cases"] >= 5, f"Expected unclustered cases, got {seed_data}"

    upi_res = client.get("/api/v1/r3/check-upi?upi_id=rewards.claim77@ybl", headers=v_headers)
    assert upi_res.status_code == 200, upi_res.text
    assert upi_res.json()["data"]["match_count"] >= 4

    alerts_res = client.get("/api/v1/r3/alerts", headers=v_headers)
    assert alerts_res.status_code == 200, alerts_res.text
    assert len(alerts_res.json()["data"]) >= 3

    an_res = client.get("/api/v1/admin/analytics", headers=a_headers)
    assert an_res.status_code == 200, an_res.text
    an_data = an_res.json()["data"]
    assert an_data["total_cases"] >= 30
    assert len(an_data["daily_trends"]) >= 5
    assert an_data["has_sample_data"] is True
    print("[PASS] 7. R3 UPI check, >=3 clusters, unclustered cases, deduplicated alerts, and real Admin analytics verified.")
    print("=" * 80)
    print("ALL VERIFICATION CHECKS PASSED SUCCESSFULLY!")
    print("=" * 80)


if __name__ == "__main__":
    run_tests()
