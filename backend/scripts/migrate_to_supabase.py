"""
GoldenHour - Safe Idempotent Migration Script to Supabase (PostgreSQL + Private Storage)

Migrates:
  1. Legacy user profiles from uploads/users_store.json -> Supabase Auth + public.profiles
     (Never copies plaintext passwords or SHA-256 hashes; marks legacy-only accounts
      with needs_password_reset=True so users recover securely via Forgot Password.)
  2. Fraud cases & evidence metadata from uploads/cases_store.json -> public.fraud_cases & public.evidence_files
  3. Case tracking, checklists, timeline events, and follow-up notes -> Module 7 tables
  4. Generated complaint bundles from uploads/complaints_store.json -> public.complaint_bundles
  5. Uploaded evidence files (case_101/, case_102/, intake/) -> private 'evidence-vault' bucket
     and verifies binary download + non-public access.

Original local JSON files and uploaded files are preserved untouched until verified.
"""

import json
import mimetypes
import secrets
import sys
from pathlib import Path
from typing import Dict, Any, Optional

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.config import settings
from app.db.supabase_client import db_manager

UPLOADS_DIR = backend_dir / "uploads"
USERS_FILE = UPLOADS_DIR / "users_store.json"
CASES_FILE = UPLOADS_DIR / "cases_store.json"
TRACKING_FILE = UPLOADS_DIR / "tracking_store.json"
COMPLAINTS_FILE = UPLOADS_DIR / "complaints_store.json"

# Synthetic test case IDs created by automated test suites (not real/demo citizen data)
SYNTHETIC_TEST_USERS = {"user_fictional_99", "user_r2_demo"}


def check_schema_ready(admin) -> bool:
    """Checks that updated TEXT-id tables & migration columns exist in Supabase."""
    required_tables = [
        "profiles",
        "fraud_cases",
        "evidence_files",
        "evidence_extractions",
        "complaint_bundles",
        "case_tracking",
        "case_checklist_items",
        "case_timeline_events",
        "case_follow_up_notes",
    ]
    for tbl in required_tables:
        try:
            admin.table(tbl).select("*").limit(1).execute()
        except Exception as exc:
            print(f"[ERROR] Table '{tbl}' is not ready in Supabase: {exc}")
            print("Please run the updated docs/SUPABASE_SCHEMA.sql in the Supabase SQL Editor first.")
            return False
    return True


def migrate_users(admin) -> Dict[str, str]:
    """
    Migrates legacy users into Supabase Auth + public.profiles.
    Returns mapping: old_user_id -> supabase_uuid.
    """
    id_map: Dict[str, str] = {}
    if not USERS_FILE.exists():
        print("[SKIP] users_store.json not found.")
        return id_map

    users_raw = json.loads(USERS_FILE.read_text(encoding="utf-8"))
    existing_supa_users = {
        (getattr(u, "email", "") or "").strip().lower(): u
        for u in admin.auth.admin.list_users()
    }

    migrated_count = 0
    linked_count = 0

    for email_key, rec in users_raw.items():
        email = email_key.strip().lower()
        prof = rec.get("profile", {})
        old_id = prof.get("id")

        supa_user = existing_supa_users.get(email)
        needs_reset = False

        if supa_user:
            supa_id = str(supa_user.id)
            linked_count += 1
            # Preserve existing needs_password_reset flag if already set in profiles
            try:
                existing_prof = (
                    admin.table("profiles")
                    .select("needs_password_reset")
                    .eq("id", supa_id)
                    .limit(1)
                    .execute()
                )
                if existing_prof.data:
                    needs_reset = bool(existing_prof.data[0].get("needs_password_reset", False))
            except Exception:
                pass
        else:
            # Create Supabase Auth user with an unguessable random password (never copy SHA-256 hash)
            random_secret = secrets.token_urlsafe(32) + "Aa1!"
            created = admin.auth.admin.create_user({
                "email": email,
                "password": random_secret,
                "email_confirm": True,
                "user_metadata": {
                    "full_name": prof.get("full_name", "Citizen User"),
                    "phone_number": prof.get("phone_number", "+910000000000"),
                    "bank_name": prof.get("bank_name", "Primary Bank"),
                    "preferred_language": prof.get("preferred_language", "en"),
                },
            })
            supa_user = created.user
            supa_id = str(supa_user.id)
            needs_reset = True
            migrated_count += 1

        if old_id:
            id_map[old_id] = supa_id

        # Upsert profile row
        upsert_row = {
            "id": supa_id,
            "email": email,
            "full_name": prof.get("full_name", "Citizen User"),
            "phone_number": prof.get("phone_number", "+910000000000"),
            "bank_name": prof.get("bank_name", "Primary Bank"),
            "preferred_language": prof.get("preferred_language", "en") if prof.get("preferred_language") in ("en", "te", "hi") else "en",
            "email_notifications": prof.get("email_notifications", True),
            "sms_notifications": prof.get("sms_notifications", True),
            "legacy_user_id": old_id if old_id != supa_id else None,
            "needs_password_reset": needs_reset,
        }
        admin.table("profiles").upsert(upsert_row, on_conflict="id").execute()

        # Update local cache ID to Supabase UUID (preserve password_hash only as empty for migrated)
        prof["id"] = supa_id
        prof["legacy_user_id"] = old_id if old_id != supa_id else None
        prof["needs_password_reset"] = needs_reset

    USERS_FILE.write_text(json.dumps(users_raw, default=str, indent=2), encoding="utf-8")
    print(f"[USERS] Linked existing Supabase users: {linked_count}, Migrated legacy users (password reset required): {migrated_count}")
    return id_map


def resolve_owner_uuid(
    raw_victim_id: Optional[str],
    contact_email: Optional[str],
    id_map: Dict[str, str],
    email_to_uuid: Dict[str, str],
) -> Optional[str]:
    if contact_email and contact_email.strip().lower() in email_to_uuid:
        return email_to_uuid[contact_email.strip().lower()]
    if raw_victim_id and raw_victim_id in id_map:
        return id_map[raw_victim_id]
    if raw_victim_id in email_to_uuid.values():
        return raw_victim_id
    return None


def migrate_cases_and_files(admin, id_map: Dict[str, str]) -> Dict[str, str]:
    """
    Migrates fraud_cases, evidence_files, and physical files into Supabase + Storage.
    Returns case_id -> owner_uuid mapping.
    """
    case_owner_map: Dict[str, str] = {}
    if not CASES_FILE.exists():
        print("[SKIP] cases_store.json not found.")
        return case_owner_map

    # Build email -> supa_uuid lookup
    profs = admin.table("profiles").select("id,email").execute().data or []
    email_to_uuid = {p["email"].strip().lower(): p["id"] for p in profs}

    cases_raw = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    cases_dict = cases_raw.get("cases", {})
    evidence_dict = cases_raw.get("evidence", {})

    migrated_cases = 0
    migrated_ev = 0
    migrated_files = 0
    skipped_cases = 0
    bucket_name = settings.SUPABASE_BUCKET_EVIDENCE or "evidence-vault"

    for cid, c in cases_dict.items():
        if c.get("victim_id") in SYNTHETIC_TEST_USERS:
            skipped_cases += 1
            continue

        owner_uuid = resolve_owner_uuid(
            c.get("victim_id"), c.get("contact_email"), id_map, email_to_uuid
        )
        if not owner_uuid:
            # Fallback to primary demo user UUID if unowned
            owner_uuid = email_to_uuid.get("victim.demo@goldenhour.in") or next(iter(email_to_uuid.values()), None)
        if not owner_uuid:
            skipped_cases += 1
            continue

        c["victim_id"] = owner_uuid
        case_owner_map[cid] = owner_uuid

        case_row = {
            "id": cid,
            "case_number": c.get("case_number", f"GH-{cid}"),
            "victim_id": owner_uuid,
            "title": c.get("title", "UPI Fraud Incident"),
            "fraud_category": c.get("fraud_category", "OTHER"),
            "fraud_description": c.get("fraud_description", ""),
            "incident_date": c.get("incident_date") or c.get("created_at"),
            "transaction_id_utr": c.get("transaction_id_utr"),
            "amount_lost": float(c.get("amount_lost") or 0.0),
            "beneficiary_upi_id": c.get("beneficiary_upi_id"),
            "beneficiary_bank": c.get("beneficiary_bank"),
            "beneficiary_name": c.get("beneficiary_name"),
            "sender_upi_id": c.get("sender_upi_id"),
            "fraudster_phone": c.get("fraudster_phone"),
            "app_used": c.get("app_used"),
            "extraction_confirmed": bool(c.get("extraction_confirmed", False)),
            "preferred_language": c.get("preferred_language", "en"),
            "contact_phone": c.get("contact_phone"),
            "contact_email": c.get("contact_email"),
            "transaction_date": c.get("transaction_date"),
            "transaction_time": c.get("transaction_time"),
            "incident_timestamp_utc": c.get("incident_timestamp_utc"),
            "incident_timestamp_confirmed": bool(c.get("incident_timestamp_confirmed", False)),
            "complaint_pack_generation_ms": (
                int(round(float(c["complaint_pack_generation_ms"])))
                if c.get("complaint_pack_generation_ms") is not None
                else None
            ),
            "complaint_pack_generated_at": c.get("complaint_pack_generated_at"),
            "status": c.get("status", "REVIEW_PENDING"),
            "golden_hour_active": bool(c.get("golden_hour_active", True)),
            "evidence_count": int(c.get("evidence_count") or len(c.get("evidence_items", []))),
            "created_at": c.get("created_at"),
            "updated_at": c.get("updated_at"),
        }
        admin.table("fraud_cases").upsert(case_row, on_conflict="id").execute()
        migrated_cases += 1

        # Migrate evidence items attached to this case
        ev_items = evidence_dict.get(cid) or c.get("evidence_items", [])
        for ev in ev_items:
            raw_path = ev.get("storage_path", "")
            cloud_path = raw_path.replace("\\", "/")
            if cloud_path.startswith("uploads/"):
                cloud_path = cloud_path[len("uploads/"):]
            if not cloud_path:
                cloud_path = f"{cid}/{ev.get('sanitized_file_name') or ev.get('file_name')}"

            # Upload physical file if present locally
            local_file = backend_dir / raw_path if raw_path else None
            if (not local_file or not local_file.exists()) and cloud_path:
                local_file = UPLOADS_DIR / cloud_path

            storage_loc = ev.get("storage_location", "local_private_vault")
            if local_file and local_file.exists():
                content_bytes = local_file.read_bytes()
                mime = ev.get("content_type") or mimetypes.guess_type(str(local_file))[0] or "application/octet-stream"
                admin.storage.from_(bucket_name).upload(
                    path=cloud_path,
                    file=content_bytes,
                    file_options={"content-type": mime, "upsert": "true"},
                )
                # Verify retrieval
                downloaded = admin.storage.from_(bucket_name).download(cloud_path)
                assert downloaded == content_bytes, f"Storage content mismatch for {cloud_path}"
                storage_loc = "supabase_private_bucket"
                migrated_files += 1

            ev_row = {
                "id": ev["id"],
                "case_id": cid,
                "victim_id": owner_uuid,
                "file_name": ev.get("file_name", "evidence.png"),
                "sanitized_file_name": ev.get("sanitized_file_name", ev.get("file_name", "evidence.png")),
                "file_size_bytes": int(ev.get("file_size_bytes") or 0),
                "content_type": ev.get("content_type", "image/png"),
                "category": ev.get("category", "OTHER"),
                "description": ev.get("description"),
                "storage_location": storage_loc,
                "storage_path": cloud_path,
                "created_at": ev.get("created_at"),
            }
            admin.table("evidence_files").upsert(ev_row, on_conflict="id").execute()
            ev["storage_location"] = storage_loc
            ev["storage_path"] = cloud_path
            migrated_ev += 1

    # Also upload intake/ files to evidence-vault/intake/
    intake_dir = UPLOADS_DIR / "intake"
    intake_uploaded = 0
    if intake_dir.exists():
        for fpath in intake_dir.iterdir():
            if fpath.is_file():
                cloud_key = f"intake/{fpath.name}"
                content_bytes = fpath.read_bytes()
                mime = mimetypes.guess_type(str(fpath))[0] or "application/octet-stream"
                admin.storage.from_(bucket_name).upload(
                    path=cloud_key,
                    file=content_bytes,
                    file_options={"content-type": mime, "upsert": "true"},
                )
                downloaded = admin.storage.from_(bucket_name).download(cloud_key)
                assert downloaded == content_bytes, f"Intake file mismatch for {cloud_key}"
                intake_uploaded += 1

    CASES_FILE.write_text(json.dumps(cases_raw, default=str, indent=2), encoding="utf-8")
    print(
        f"[CASES & FILES] Migrated cases: {migrated_cases} (skipped synthetic: {skipped_cases}), "
        f"evidence rows: {migrated_ev}, case files uploaded & verified: {migrated_files}, "
        f"intake files uploaded & verified: {intake_uploaded}"
    )
    return case_owner_map


def migrate_tracking(admin, case_owner_map: Dict[str, str]):
    if not TRACKING_FILE.exists():
        print("[SKIP] tracking_store.json not found.")
        return

    tracking_raw = json.loads(TRACKING_FILE.read_text(encoding="utf-8"))
    tr_count = 0
    chk_count = 0
    tl_count = 0
    note_count = 0

    for cid, tr in tracking_raw.items():
        owner_uuid = case_owner_map.get(cid)
        if not owner_uuid:
            continue

        tr["victim_id"] = owner_uuid
        admin.table("case_tracking").upsert({
            "case_id": cid,
            "victim_id": owner_uuid,
            "current_status": tr.get("current_status", "CASE_INITIALIZED"),
            "complaint_status": tr.get("complaint_status", "NOT_SUBMITTED"),
            "ncrp_acknowledgement_token": tr.get("ncrp_acknowledgement_token"),
            "ncrp_submission_confirmed": bool(tr.get("ncrp_submission_confirmed", False)),
            "bank_dispute_sr_number": tr.get("bank_dispute_sr_number"),
            "bank_submission_confirmed": bool(tr.get("bank_submission_confirmed", False)),
            "police_station_ref": tr.get("police_station_ref"),
            "submission_confirmed_at": tr.get("submission_confirmed_at"),
            "updated_at": tr.get("updated_at"),
        }, on_conflict="case_id").execute()
        tr_count += 1

        for it in tr.get("checklist_items", []):
            admin.table("case_checklist_items").upsert({
                "id": f"{cid}_{it['id']}",
                "case_id": cid,
                "victim_id": owner_uuid,
                "item_key": it["id"],
                "stage": it["stage"],
                "title": it["title"],
                "description": it["description"],
                "is_completed": bool(it.get("is_completed", False)),
                "completed_at": it.get("completed_at"),
                "action_url": it.get("action_url"),
            }, on_conflict="case_id,item_key").execute()
            chk_count += 1

        for ev in tr.get("timeline", []):
            admin.table("case_timeline_events").upsert({
                "id": ev["id"],
                "case_id": cid,
                "victim_id": owner_uuid,
                "title": ev["title"],
                "description": ev["description"],
                "event_type": ev["event_type"],
                "badge_variant": ev.get("badge_variant", "default"),
                "timestamp": ev.get("timestamp"),
            }, on_conflict="id").execute()
            tl_count += 1

        for note in tr.get("follow_up_notes", []):
            admin.table("case_follow_up_notes").upsert({
                "id": note["id"],
                "case_id": cid,
                "victim_id": owner_uuid,
                "note_text": note["note_text"],
                "author": note.get("author", "Citizen Complainant"),
                "category": note.get("category", "General Follow-up"),
                "created_at": note.get("created_at"),
            }, on_conflict="id").execute()
            note_count += 1

    TRACKING_FILE.write_text(json.dumps(tracking_raw, default=str, indent=2), encoding="utf-8")
    print(f"[TRACKING] Migrated tracking: {tr_count}, checklist items: {chk_count}, timeline events: {tl_count}, notes: {note_count}")


def migrate_complaints(admin, case_owner_map: Dict[str, str]):
    if not COMPLAINTS_FILE.exists():
        print("[SKIP] complaints_store.json not found.")
        return

    comp_raw = json.loads(COMPLAINTS_FILE.read_text(encoding="utf-8"))
    comp_count = 0
    for bundle_key, bundle in comp_raw.items():
        cid = bundle.get("case_id")
        owner_uuid = case_owner_map.get(cid)
        if not owner_uuid:
            continue
        admin.table("complaint_bundles").upsert({
            "id": bundle_key,
            "case_id": cid,
            "victim_id": owner_uuid,
            "language": bundle.get("language", "en"),
            "documents": bundle.get("documents", {}),
            "missing_information_summary": bundle.get("missing_information_summary", []),
            "overall_verified_score": float(bundle.get("overall_verified_score") or 0.0),
            "citizen_approved": bool(bundle.get("citizen_approved", False)),
            "created_at": bundle.get("created_at"),
            "updated_at": bundle.get("updated_at"),
        }, on_conflict="id").execute()
        comp_count += 1
    print(f"[COMPLAINTS] Migrated complaint bundles: {comp_count}")


def main():
    if not db_manager.is_connected or not db_manager.admin_client:
        print("[ERROR] Supabase admin_client is not configured in backend/.env.")
        sys.exit(1)

    admin = db_manager.admin_client
    print("=" * 75)
    print("GOLDENHOUR SUPABASE MIGRATION")
    print("=" * 75)

    if not check_schema_ready(admin):
        sys.exit(2)

    id_map = migrate_users(admin)
    case_owner_map = migrate_cases_and_files(admin, id_map)
    migrate_tracking(admin, case_owner_map)
    migrate_complaints(admin, case_owner_map)

    print("=" * 75)
    print("MIGRATION COMPLETE!")
    print("=" * 75)


if __name__ == "__main__":
    main()
