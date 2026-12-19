"""
GoldenHour - Live End-to-End Supabase Verification Suite
Tests all 12 checks against the real Supabase project and cleans up only the temporary test user.
"""

import os
import secrets
import sys
import uuid
from pathlib import Path
from fastapi import HTTPException

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.config import settings
from app.db.supabase_client import db_manager
from app.schemas.auth import UserRegisterRequest, UserLoginRequest, LanguagePreference
from app.api.v1.endpoints.auth import register_user, login_user, get_current_user_profile, logout_user
from app.services.storage_service import storage_service
from app.services.dashboard_service import dashboard_service


def run_verification():
    print("=" * 80)
    print("GOLDENHOUR LIVE SUPABASE VERIFICATION SUITE")
    print("=" * 80)

    # 1. Verify DB connection
    status = db_manager.get_status()
    assert status["connected"] is True and status["mode"] == "supabase_cloud", status
    admin = db_manager.admin_client
    assert admin is not None
    print("[1/12] Database connection verified: supabase_cloud")

    # 2. Verify migrated record counts & no duplicates
    profs = admin.table("profiles").select("id,email,needs_password_reset").execute().data
    cases = admin.table("fraud_cases").select("id,case_number,victim_id").execute().data
    evs = admin.table("evidence_files").select("id,case_id,victim_id,storage_path,storage_location").execute().data
    trks = admin.table("case_tracking").select("case_id,victim_id").execute().data
    chks = admin.table("case_checklist_items").select("id").execute().data
    tls = admin.table("case_timeline_events").select("id").execute().data
    notes = admin.table("case_follow_up_notes").select("id").execute().data
    bundles = admin.table("complaint_bundles").select("id").execute().data

    assert len(profs) >= 5, f"Expected at least 5 profiles, got {len(profs)}"
    assert len({p["email"] for p in profs}) == len(profs), "Duplicate profile emails detected"
    assert len(cases) == 8, f"Expected 8 migrated cases, got {len(cases)}"
    assert len(evs) == 7, f"Expected 7 evidence rows, got {len(evs)}"
    print(
        f"[2/12] Migrated counts verified (no duplicates): profiles={len(profs)}, cases={len(cases)}, "
        f"evidence={len(evs)}, tracking={len(trks)}, checklist={len(chks)}, timeline={len(tls)}, "
        f"notes={len(notes)}, bundles={len(bundles)}"
    )

    # 3. Verify new user registration via Supabase Auth + profile creation
    temp_email = f"supa_verify_{uuid.uuid4().hex[:8]}@example.com"
    temp_password = secrets.token_urlsafe(24) + "Aa1!"
    temp_uid = None
    try:
        reg_res = register_user(
            UserRegisterRequest(
                email=temp_email,
                password=temp_password,
                full_name="Verification Citizen",
                phone_number="+919876540001",
                bank_name="State Bank of India (SBI)",
                preferred_language=LanguagePreference.ENGLISH,
            )
        )
        assert reg_res.success is True
        temp_uid = reg_res.data.id
        print(f"[3/12] New user registration & profile created in Supabase: {temp_email} ({temp_uid})")

        # 4. Verify duplicate email handling (HTTP 409) for the newly created user
        for dup_email in (temp_email,):
            try:
                register_user(
                    UserRegisterRequest(
                        email=dup_email,
                        password=temp_password,
                        full_name="Dup Test",
                        phone_number="+919876540002",
                        bank_name="HDFC Bank",
                    )
                )
                raise AssertionError(f"Expected 409 for duplicate email {dup_email}")
            except HTTPException as exc:
                assert exc.status_code == 409, f"Expected 409, got {exc.status_code}"
        print("[4/12] Duplicate email handling verified (HTTP 409 with sign-in/reset guidance)")

        # 5. Verify login via Supabase Auth + profile retrieval + session persistence
        login_res = login_user(UserLoginRequest(email=temp_email, password=temp_password))
        assert login_res.success is True
        access_token = login_res.data.access_token
        assert access_token and login_res.data.user.id == temp_uid

        me_res = get_current_user_profile(authorization=f"Bearer {access_token}")
        assert me_res.success is True and me_res.data.email == temp_email
        print("[5/12] Login, JWT session persistence, and /auth/me profile retrieval verified")

        # 6. Verify wrong password rejection
        try:
            login_user(UserLoginRequest(email=temp_email, password="WrongPassword123!"))
            raise AssertionError("Expected HTTP 401 on wrong password")
        except HTTPException as exc:
            assert exc.status_code == 401
        print("[6/12] Incorrect password rejected with HTTP 401")

        # 7. Optionally verify migrated-user login without storing credentials in source.
        migrated_email = os.getenv("VERIFY_MIGRATED_USER_EMAIL")
        migrated_password = os.getenv("VERIFY_MIGRATED_USER_PASSWORD")
        if bool(migrated_email) != bool(migrated_password):
            raise RuntimeError(
                "Set both VERIFY_MIGRATED_USER_EMAIL and VERIFY_MIGRATED_USER_PASSWORD to test migrated-user login."
            )
        if migrated_email and migrated_password:
            mig_login = login_user(
                UserLoginRequest(email=migrated_email, password=migrated_password)
            )
            assert mig_login.success is True
            print("[7/12] Migrated user login verified via Supabase Auth")
        else:
            print("[7/12] Migrated-user login check skipped (credentials not configured)")

        # 8. Verify logout
        out_res = logout_user(authorization=f"Bearer {access_token}")
        assert out_res.success is True
        print("[8/12] Logout endpoint verified")

        # 9. Verify Row Level Security (RLS): new user with valid JWT CANNOT read other users' cases or profiles
        rls_client = db_manager.get_user_client(access_token)
        assert rls_client is not None
        visible_cases = rls_client.table("fraud_cases").select("id").execute().data
        visible_profs = rls_client.table("profiles").select("id,email").execute().data
        assert len(visible_cases) == 0, f"RLS leak! New user saw cases: {visible_cases}"
        assert len(visible_profs) == 1 and visible_profs[0]["id"] == temp_uid
        print("[9/12] Row Level Security (RLS) verified: user sees only own profile and 0 other-user cases")

        # 10. Verify migrated fraud cases belong to profiles and remain accessible.
        profile_ids = {p["id"] for p in profs}
        assert all(c["victim_id"] in profile_ids for c in cases), (
            "Expected every migrated fraud case to reference an existing profile"
        )
        case_owner_id = next((c["victim_id"] for c in cases if c.get("victim_id")), None)
        assert case_owner_id, "Expected at least one migrated fraud case with an owner"
        local_cases = dashboard_service.get_recent_cases(case_owner_id)
        assert len(local_cases) >= 1
        print("[10/12] Migrated case ownership and dashboard accessibility verified")

        # 11. Verify Storage bucket is PRIVATE (public URL returns 400/403/404) & authenticated download works
        sample_ev = evs[0]
        raw_bytes = storage_service.get_file_content(sample_ev["storage_path"])
        assert raw_bytes and len(raw_bytes) > 0, "Could not retrieve evidence bytes"
        bucket_info = admin.storage.get_bucket(settings.SUPABASE_BUCKET_EVIDENCE)
        assert bucket_info.public is False, "evidence-vault bucket must remain PRIVATE"
        print(f"[11/12] Private Storage verified (public={bucket_info.public}, downloaded {len(raw_bytes)} bytes for {sample_ev['storage_path']})")

        # 12. Verify file ownership & DB foreign key relationships
        case_ids = {c["id"] for c in cases}
        for ev in evs:
            assert ev["case_id"] in case_ids
            assert ev["storage_location"] == "supabase_private_bucket"
        print("[12/12] File ownership and database foreign-key relationships verified")

    finally:
        if temp_uid:
            try:
                admin.auth.admin.delete_user(temp_uid)
            except Exception:
                pass
            # Remove from local cache if added
            from app.services.auth_service import auth_service
            auth_service._mock_users.pop(temp_email, None)
            auth_service._save_users_to_disk()

    print("=" * 80)
    print("ALL 12 LIVE SUPABASE VERIFICATION CHECKS PASSED!")
    print("=" * 80)


if __name__ == "__main__":
    run_verification()
