import hmac
import secrets
import uuid
import hashlib
import json
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional
from app.schemas.auth import (
    UserProfile,
    UserRegisterRequest,
    UserLoginRequest,
    ProfileUpdateRequest,
    LanguagePreference,
    UserRole,
    HelperStatus,
)
from app.db.supabase_client import db_manager

USER_STORE_FILE = Path(__file__).resolve().parent.parent.parent / "uploads" / "users_store.json"
TOKEN_STORE_FILE = Path(__file__).resolve().parent.parent.parent / "uploads" / "tokens_store.json"


class EmailAlreadyExistsError(ValueError):
    """Raised when registration uses an email already present in Supabase Auth or legacy store."""
    pass


class LegacyRecoveryRequiredError(ValueError):
    """Raised when a pre-Supabase local user exists but has not set a Supabase Auth password yet."""
    pass


class RoleAccessDeniedError(PermissionError):
    """Raised when role verification, helper approval, or account status blocks access."""
    pass


class HelperStatusConflictError(ValueError):
    """Raised when attempting a duplicate or redundant helper status transition."""
    pass


class AuthService:
    def __init__(self):
        # Local fallback store (preserved for offline fallback & legacy migration reference)
        self._mock_users: Dict[str, Dict[str, Any]] = {}
        self._mock_tokens: Dict[str, str] = {}
        self._seed_demo_user()
        self._load_users_from_disk()
        self._load_tokens_from_disk()

    def _hash_password(self, password: str) -> str:
        salt = secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), 260000
        ).hex()
        return f"pbkdf2_sha256$260000${salt}${digest}"

    def _verify_password(self, password: str, stored_hash: str) -> bool:
        if not stored_hash:
            return False
        if stored_hash.startswith("pbkdf2_sha256$"):
            try:
                _, iter_str, salt, expected = stored_hash.split("$", 3)
                digest = hashlib.pbkdf2_hmac(
                    "sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iter_str)
                ).hex()
                return hmac.compare_digest(digest, expected)
            except Exception:
                return False
        legacy_sha = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(legacy_sha, stored_hash)

    def _seed_demo_user(self):
        """Pre-seeds realistic fictional Victim, Approved Helper, and Admin accounts for local fallback testing."""
        now = datetime.now()
        demo_user = UserProfile(
            id="user_demo_772",
            email="victim.demo@goldenhour.in",
            full_name="Vikramaditya Sharma",
            phone_number="+919876543210",
            bank_name="Axis Bank",
            preferred_language=LanguagePreference.ENGLISH,
            role=UserRole.VICTIM,
            helper_status=HelperStatus.NONE,
            is_active=True,
            created_at=now - timedelta(days=12),
            updated_at=now,
            email_notifications=True,
            sms_notifications=True,
        )
        self._mock_users[demo_user.email] = {
            "profile": demo_user,
            "password_hash": self._hash_password("Demo@1234"),
        }

        demo_helper = UserProfile(
            id="helper_demo_101",
            email="helper.demo@goldenhour.in",
            full_name="Meera Krishnan",
            phone_number="+919811223344",
            bank_name="HDFC Bank",
            preferred_language=LanguagePreference.ENGLISH,
            role=UserRole.HELPER,
            helper_status=HelperStatus.APPROVED,
            is_active=True,
            helper_organization="CyberSahayak Legal & Banking Aid",
            helper_specialization="UPI Lien & 1930 Escalation",
            helper_bio="Certified cyber-fraud volunteer assisting victims with 1930 filing and bank nodal lien requests.",
            approved_at=now - timedelta(days=10),
            created_at=now - timedelta(days=15),
            updated_at=now,
            email_notifications=True,
            sms_notifications=True,
        )
        self._mock_users[demo_helper.email] = {
            "profile": demo_helper,
            "password_hash": self._hash_password("Helper@1234"),
        }

        demo_admin = UserProfile(
            id="admin_demo_001",
            email="admin@goldenhour.in",
            full_name="Arjun Mehta (Command Admin)",
            phone_number="+919900112233",
            bank_name="Reserve Cyber Cell",
            preferred_language=LanguagePreference.ENGLISH,
            role=UserRole.ADMIN,
            helper_status=HelperStatus.NONE,
            is_active=True,
            created_at=now - timedelta(days=30),
            updated_at=now,
            email_notifications=True,
            sms_notifications=True,
        )
        self._mock_users[demo_admin.email] = {
            "profile": demo_admin,
            "password_hash": self._hash_password("Admin@1234"),
        }

    def _save_users_to_disk(self):
        try:
            USER_STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
            data = {}
            for email, rec in self._mock_users.items():
                prof = rec["profile"]
                data[email] = {
                    "profile": prof.dict() if hasattr(prof, "dict") else prof.model_dump(),
                    "password_hash": rec["password_hash"]
                }
            with open(USER_STORE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, default=str, indent=2)
        except Exception as e:
            print(f"[AuthService] Could not persist users: {e}")

    def _load_users_from_disk(self):
        try:
            if USER_STORE_FILE.exists():
                with open(USER_STORE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for email, rec in data.items():
                        prof_data = rec["profile"]
                        if isinstance(prof_data.get("created_at"), str):
                            prof_data["created_at"] = datetime.fromisoformat(prof_data["created_at"])
                        if isinstance(prof_data.get("updated_at"), str):
                            prof_data["updated_at"] = datetime.fromisoformat(prof_data["updated_at"])
                        self._mock_users[email.strip().lower()] = {
                            "profile": UserProfile(**prof_data),
                            "password_hash": rec["password_hash"]
                        }
        except Exception as e:
            print(f"[AuthService] Could not load users: {e}")

    def _save_tokens_to_disk(self):
        try:
            TOKEN_STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(TOKEN_STORE_FILE, "w", encoding="utf-8") as f:
                json.dump(self._mock_tokens, f, indent=2)
        except Exception as e:
            print(f"[AuthService] Could not persist tokens: {e}")

    def _load_tokens_from_disk(self):
        try:
            if TOKEN_STORE_FILE.exists():
                with open(TOKEN_STORE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self._mock_tokens.update(data)
        except Exception as e:
            print(f"[AuthService] Could not load tokens: {e}")

    def _db_client(self):
        """Returns admin_client (backend-only) for profile sync when available, else anon client."""
        return db_manager.admin_client or db_manager.client

    def _find_supabase_auth_user_by_email(self, email: str):
        """Finds an existing Supabase Auth user by email using backend-only admin_client."""
        if not db_manager.admin_client:
            return None
        try:
            users = db_manager.admin_client.auth.admin.list_users()
            target = email.strip().lower()
            for u in users:
                if (getattr(u, "email", "") or "").strip().lower() == target:
                    return u
        except Exception:
            pass
        return None

    @staticmethod
    def _parse_dt(val: Any) -> Optional[datetime]:
        if isinstance(val, datetime):
            return val
        if isinstance(val, str) and val.strip():
            try:
                return datetime.fromisoformat(val.replace("Z", "+00:00"))
            except Exception:
                return None
        return None

    def _row_to_profile(
        self,
        row: Dict[str, Any],
        app_meta: Optional[Dict[str, Any]] = None,
        legacy_prof: Optional[UserProfile] = None,
    ) -> UserProfile:
        meta = app_meta or {}
        raw_role = row.get("role") or meta.get("role") or (legacy_prof.role.value if legacy_prof else "VICTIM")
        raw_h_status = (
            row.get("helper_status")
            or meta.get("helper_status")
            or (legacy_prof.helper_status.value if legacy_prof else "NONE")
        )
        try:
            role_val = UserRole(str(raw_role).upper())
        except Exception:
            role_val = UserRole.VICTIM
        try:
            h_status_val = HelperStatus(str(raw_h_status).upper())
        except Exception:
            h_status_val = HelperStatus.NONE

        is_active = row.get("is_active")
        if is_active is None:
            is_active = meta.get("is_active", legacy_prof.is_active if legacy_prof else True)

        return UserProfile(
            id=str(row["id"]),
            email=row["email"],
            full_name=row["full_name"],
            phone_number=row["phone_number"],
            bank_name=row["bank_name"],
            preferred_language=LanguagePreference(row.get("preferred_language") or "en"),
            role=role_val,
            helper_status=h_status_val,
            is_active=bool(is_active),
            helper_organization=row.get("helper_organization") or meta.get("helper_organization") or (legacy_prof.helper_organization if legacy_prof else None),
            helper_specialization=row.get("helper_specialization") or meta.get("helper_specialization") or (legacy_prof.helper_specialization if legacy_prof else None),
            helper_bio=row.get("helper_bio") or meta.get("helper_bio") or (legacy_prof.helper_bio if legacy_prof else None),
            approved_at=self._parse_dt(row.get("approved_at") or meta.get("approved_at")),
            approved_by=row.get("approved_by") or meta.get("approved_by"),
            created_at=self._parse_dt(row.get("created_at")) or datetime.now(),
            updated_at=self._parse_dt(row.get("updated_at")) or datetime.now(),
            email_notifications=row.get("email_notifications", True),
            sms_notifications=row.get("sms_notifications", True),
            legacy_user_id=row.get("legacy_user_id"),
            needs_password_reset=bool(row.get("needs_password_reset", False)),
        )

    def _sync_supabase_app_metadata(
        self, supa_user_id: str, profile: UserProfile, raise_on_error: bool = False
    ) -> None:
        """Persists authoritative role & helper approval metadata in Supabase Auth app_metadata (server-only)."""
        if not db_manager.admin_client:
            if raise_on_error and db_manager.is_connected:
                raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is required to persist helper status in Supabase Auth.")
            return
        try:
            db_manager.admin_client.auth.admin.update_user_by_id(
                supa_user_id,
                {
                    "app_metadata": {
                        "role": profile.role.value,
                        "helper_status": profile.helper_status.value,
                        "is_active": profile.is_active,
                        "helper_organization": profile.helper_organization,
                        "helper_specialization": profile.helper_specialization,
                        "helper_bio": profile.helper_bio,
                        "approved_at": profile.approved_at.isoformat() if profile.approved_at else None,
                        "approved_by": profile.approved_by,
                    }
                },
            )
        except Exception as e:
            print(f"[AuthService] Supabase app_metadata sync note: {e}")
            if raise_on_error:
                raise RuntimeError(f"Failed to update helper authorization in Supabase Auth: {e}") from e

    def _fetch_or_upsert_supabase_profile(
        self,
        supa_user_id: str,
        email: str,
        fallback_meta: Optional[Dict[str, Any]] = None,
        app_meta: Optional[Dict[str, Any]] = None,
    ) -> UserProfile:
        """
        Retrieves the user profile from Supabase `public.profiles` by Supabase Auth user ID.
        Authoritative role/helper_status is read from `profiles` or server-only `app_metadata`.
        """
        client = self._db_client()
        normalized_email = email.strip().lower()
        legacy_rec = self._mock_users.get(normalized_email)
        legacy_prof: Optional[UserProfile] = legacy_rec.get("profile") if legacy_rec else None
        meta = fallback_meta or {}
        a_meta = app_meta or {}

        if not a_meta and db_manager.admin_client:
            try:
                u_obj = db_manager.admin_client.auth.admin.get_user_by_id(supa_user_id)
                if u_obj and getattr(u_obj, "user", None):
                    a_meta = getattr(u_obj.user, "app_metadata", None) or {}
            except Exception:
                pass

        if client:
            try:
                existing = (
                    client.table("profiles")
                    .select("*")
                    .eq("id", supa_user_id)
                    .limit(1)
                    .execute()
                )
                if existing.data:
                    prof = self._row_to_profile(existing.data[0], app_meta=a_meta, legacy_prof=legacy_prof)
                    self._mock_users[normalized_email] = {
                        "profile": prof,
                        "password_hash": legacy_rec.get("password_hash", "") if legacy_rec else "",
                    }
                    return prof
            except Exception as e:
                print(f"[AuthService] Supabase profile fetch note: {e}")

        full_name = (
            meta.get("full_name")
            or (legacy_prof.full_name if legacy_prof else None)
            or "Citizen User"
        )
        phone_number = (
            meta.get("phone_number")
            or (legacy_prof.phone_number if legacy_prof else None)
            or "+910000000000"
        )
        bank_name = (
            meta.get("bank_name")
            or (legacy_prof.bank_name if legacy_prof else None)
            or "Primary Bank"
        )
        pref_lang = (
            meta.get("preferred_language")
            or (legacy_prof.preferred_language.value if legacy_prof else "en")
        )
        raw_role = a_meta.get("role") or (legacy_prof.role.value if legacy_prof else "VICTIM")
        raw_h_status = a_meta.get("helper_status") or (legacy_prof.helper_status.value if legacy_prof else "NONE")
        role_val = UserRole(raw_role) if raw_role in ("VICTIM", "HELPER", "ADMIN") else UserRole.VICTIM
        h_status_val = HelperStatus(raw_h_status) if raw_h_status in ("NONE", "PENDING", "APPROVED", "REJECTED", "DEACTIVATED") else HelperStatus.NONE
        legacy_id = legacy_prof.id if (legacy_prof and legacy_prof.id != supa_user_id) else None

        now = datetime.now()
        profile = UserProfile(
            id=supa_user_id,
            email=normalized_email,
            full_name=full_name,
            phone_number=phone_number,
            bank_name=bank_name,
            preferred_language=LanguagePreference(pref_lang if pref_lang in ("en", "te", "hi") else "en"),
            role=role_val,
            helper_status=h_status_val,
            is_active=bool(a_meta.get("is_active", True)),
            helper_organization=a_meta.get("helper_organization") or meta.get("helper_organization"),
            helper_specialization=a_meta.get("helper_specialization") or meta.get("helper_specialization"),
            helper_bio=a_meta.get("helper_bio") or meta.get("helper_bio"),
            created_at=legacy_prof.created_at if legacy_prof else now,
            updated_at=now,
            email_notifications=legacy_prof.email_notifications if legacy_prof else True,
            sms_notifications=legacy_prof.sms_notifications if legacy_prof else True,
            legacy_user_id=legacy_id,
            needs_password_reset=False,
        )

        if client:
            base_payload = {
                "id": supa_user_id,
                "email": normalized_email,
                "full_name": profile.full_name,
                "phone_number": profile.phone_number,
                "bank_name": profile.bank_name,
                "preferred_language": profile.preferred_language.value,
                "email_notifications": profile.email_notifications,
                "sms_notifications": profile.sms_notifications,
                "legacy_user_id": legacy_id,
                "needs_password_reset": False,
            }
            extended_payload = {
                **base_payload,
                "role": profile.role.value,
                "helper_status": profile.helper_status.value,
                "is_active": profile.is_active,
                "helper_organization": profile.helper_organization,
                "helper_specialization": profile.helper_specialization,
                "helper_bio": profile.helper_bio,
            }
            try:
                client.table("profiles").upsert(extended_payload, on_conflict="id").execute()
            except Exception:
                try:
                    client.table("profiles").upsert(base_payload, on_conflict="id").execute()
                except Exception as e:
                    print(f"[AuthService] Supabase profile upsert warning: {e}")

        self._mock_users[normalized_email] = {
            "profile": profile,
            "password_hash": legacy_rec.get("password_hash", "") if legacy_rec else "",
        }
        self._save_users_to_disk()
        return profile

    def _verify_login_access(self, profile: UserProfile, selected_role: Optional[UserRole] = None) -> None:
        """Enforces backend-verified role matching, active status, and Admin approval for Helpers."""
        if not profile.is_active:
            raise RoleAccessDeniedError("Your account has been deactivated by an administrator.")

        if selected_role and profile.role != selected_role:
            raise RoleAccessDeniedError(
                f"Access denied: this account is registered as {profile.role.value}, not {selected_role.value}."
            )

        if profile.role == UserRole.HELPER:
            if profile.helper_status == HelperStatus.PENDING:
                raise RoleAccessDeniedError(
                    "Your Helper account is awaiting Admin approval before accessing the Helper Dashboard."
                )
            if profile.helper_status == HelperStatus.REJECTED:
                raise RoleAccessDeniedError(
                    "Your Helper application was rejected by an administrator."
                )
            if profile.helper_status == HelperStatus.DEACTIVATED:
                raise RoleAccessDeniedError(
                    "Your Helper account has been deactivated by an administrator."
                )
            if profile.helper_status != HelperStatus.APPROVED:
                raise RoleAccessDeniedError("Your Helper account is not approved for access.")

    def register(self, req: UserRegisterRequest) -> UserProfile:
        email = req.email.strip().lower()

        if req.role == UserRole.ADMIN:
            raise RoleAccessDeniedError(
                "Admin accounts cannot be self-registered. Contact system administration."
            )

        assigned_role = req.role if req.role in (UserRole.VICTIM, UserRole.HELPER) else UserRole.VICTIM
        assigned_helper_status = HelperStatus.PENDING if assigned_role == UserRole.HELPER else HelperStatus.NONE

        if db_manager.is_connected and db_manager.client:
            existing_supa = self._find_supabase_auth_user_by_email(email)
            if existing_supa:
                raise EmailAlreadyExistsError(
                    "An account with this email address already exists. Please sign in or reset your password."
                )

            if email in self._mock_users:
                raise EmailAlreadyExistsError(
                    "An account with this email address already exists from before the database upgrade. "
                    "Please sign in or use Forgot Password to verify ownership and set a new password."
                )

            user_meta = {
                "full_name": req.full_name,
                "phone_number": req.phone_number,
                "bank_name": req.bank_name,
                "preferred_language": req.preferred_language.value,
                "helper_organization": req.helper_organization,
                "helper_specialization": req.helper_specialization,
                "helper_bio": req.helper_bio,
            }
            app_meta = {
                "role": assigned_role.value,
                "helper_status": assigned_helper_status.value,
                "is_active": True,
                "helper_organization": req.helper_organization,
                "helper_specialization": req.helper_specialization,
                "helper_bio": req.helper_bio,
            }
            supa_user = None
            try:
                if db_manager.admin_client:
                    res = db_manager.admin_client.auth.admin.create_user({
                        "email": email,
                        "password": req.password,
                        "email_confirm": True,
                        "user_metadata": user_meta,
                        "app_metadata": app_meta,
                    })
                    supa_user = res.user
                else:
                    res = db_manager.client.auth.sign_up({
                        "email": email,
                        "password": req.password,
                        "options": {"data": user_meta},
                    })
                    supa_user = res.user
            except Exception as e:
                err_msg = str(e).lower()
                if "already" in err_msg or "exists" in err_msg or "registered" in err_msg:
                    raise EmailAlreadyExistsError(
                        "An account with this email address already exists. Please sign in or reset your password."
                    )
                raise ValueError(f"Registration failed: {e}")

            if not supa_user:
                raise ValueError("Unable to create Supabase Auth account.")

            profile = self._fetch_or_upsert_supabase_profile(
                supa_user_id=str(supa_user.id),
                email=email,
                fallback_meta=user_meta,
                app_meta=app_meta,
            )
            self._sync_supabase_app_metadata(str(supa_user.id), profile)
            return profile

        # Offline local fallback when Supabase is not configured
        if email in self._mock_users:
            raise EmailAlreadyExistsError(
                "An account with this email address already exists. Please sign in."
            )

        user_id = str(uuid.uuid4())
        now = datetime.now()
        profile = UserProfile(
            id=user_id,
            email=email,
            full_name=req.full_name,
            phone_number=req.phone_number,
            bank_name=req.bank_name,
            preferred_language=req.preferred_language,
            role=assigned_role,
            helper_status=assigned_helper_status,
            is_active=True,
            helper_organization=req.helper_organization,
            helper_specialization=req.helper_specialization,
            helper_bio=req.helper_bio,
            created_at=now,
            updated_at=now,
            email_notifications=True,
            sms_notifications=True,
        )
        self._mock_users[email] = {
            "profile": profile,
            "password_hash": self._hash_password(req.password),
        }
        self._save_users_to_disk()
        return profile

    def login(self, req: UserLoginRequest) -> Dict[str, Any]:
        email = req.email.strip().lower()

        if db_manager.is_connected and db_manager.client:
            try:
                auth_res = db_manager.client.auth.sign_in_with_password({
                    "email": email,
                    "password": req.password,
                })
            except Exception as e:
                msg = str(e).lower()
                if "email not confirmed" in msg:
                    raise ValueError("Please verify your email address or use Forgot Password to confirm your account.")
                # Check if user exists only in legacy store / needs password reset
                supa_user = self._find_supabase_auth_user_by_email(email)
                if supa_user:
                    # Check if this migrated legacy user has needs_password_reset=True
                    try:
                        prof_check = (
                            self._db_client()
                            .table("profiles")
                            .select("needs_password_reset")
                            .eq("id", str(supa_user.id))
                            .limit(1)
                            .execute()
                        )
                        if prof_check.data and prof_check.data[0].get("needs_password_reset"):
                            raise LegacyRecoveryRequiredError(
                                "Your existing GoldenHour account was migrated to Supabase. "
                                "For security, please click 'Forgot Password' to set a new password."
                            )
                    except LegacyRecoveryRequiredError:
                        raise
                    except Exception:
                        pass
                elif email in self._mock_users:
                    raise LegacyRecoveryRequiredError(
                        "Your existing GoldenHour account needs password recovery for Supabase. "
                        "Please click 'Forgot Password' to set a new password."
                    )
                raise ValueError("Invalid email or password.")

            if not auth_res.session or not auth_res.user:
                raise ValueError("Invalid email or password.")

            supa_user = auth_res.user
            profile = self._fetch_or_upsert_supabase_profile(
                supa_user_id=str(supa_user.id),
                email=email,
                fallback_meta=getattr(supa_user, "user_metadata", None) or {},
                app_meta=getattr(supa_user, "app_metadata", None) or {},
            )
            self._verify_login_access(profile, req.selected_role)
            return {
                "access_token": auth_res.session.access_token,
                "refresh_token": getattr(auth_res.session, "refresh_token", None),
                "token_type": "bearer",
                "user": profile,
            }

        # Offline local fallback
        user_record = self._mock_users.get(email)
        if not user_record or not self._verify_password(req.password, user_record.get("password_hash", "")):
            raise ValueError("Invalid email or password.")

        # Upgrade legacy SHA-256 hashes transparently to salted PBKDF2-HMAC-SHA256
        if not str(user_record.get("password_hash", "")).startswith("pbkdf2_sha256$"):
            user_record["password_hash"] = self._hash_password(req.password)
            self._save_users_to_disk()

        profile = user_record["profile"]
        self._verify_login_access(profile, req.selected_role)

        token = f"gh_token_{uuid.uuid4().hex}"
        self._mock_tokens[token] = email
        self._save_tokens_to_disk()
        return {
            "access_token": token,
            "refresh_token": None,
            "token_type": "bearer",
            "user": profile,
        }

    def forgot_password(self, email: str, redirect_to: Optional[str] = None) -> None:
        normalized_email = email.strip().lower()
        if not (db_manager.is_connected and db_manager.client):
            raise ValueError("Password reset requires Supabase connection.")
        options = {"redirect_to": redirect_to} if redirect_to else {}
        db_manager.client.auth.reset_password_for_email(normalized_email, options)

    def reset_password(self, access_token: str, new_password: str) -> None:
        if not (db_manager.is_connected and db_manager.client):
            raise ValueError("Password reset requires Supabase connection.")
        user_res = db_manager.client.auth.get_user(access_token)
        if not user_res or not user_res.user:
            raise ValueError("Invalid or expired password reset token.")
        uid = str(user_res.user.id)
        if db_manager.admin_client:
            db_manager.admin_client.auth.admin.update_user_by_id(uid, {"password": new_password})
            try:
                db_manager.admin_client.table("profiles").update(
                    {"needs_password_reset": False}
                ).eq("id", uid).execute()
            except Exception:
                pass
        else:
            user_client = db_manager.get_user_client(access_token)
            if not user_client:
                raise ValueError("Could not establish authenticated session for password reset.")
            user_client.auth.update_user({"password": new_password})

    def logout(self, token: str) -> None:
        if token in self._mock_tokens:
            self._mock_tokens.pop(token, None)
            self._save_tokens_to_disk()
        if db_manager.is_connected and db_manager.client and token:
            try:
                if db_manager.admin_client:
                    user_res = db_manager.client.auth.get_user(token)
                    if user_res and user_res.user:
                        db_manager.admin_client.auth.admin.sign_out(token)
            except Exception:
                pass

    def get_current_user(self, token: str) -> Optional[UserProfile]:
        if not token:
            return None

        if db_manager.is_connected and db_manager.client:
            try:
                res = db_manager.client.auth.get_user(token)
                if res and res.user:
                    u = res.user
                    return self._fetch_or_upsert_supabase_profile(
                        supa_user_id=str(u.id),
                        email=u.email or "",
                        fallback_meta=getattr(u, "user_metadata", None) or {},
                        app_meta=getattr(u, "app_metadata", None) or {},
                    )
            except Exception:
                return None

        # Offline fallback token lookup
        email = self._mock_tokens.get(token)
        if not email:
            return None
        return self._mock_users.get(email, {}).get("profile")

    def get_user_by_id(self, user_id: str) -> Optional[UserProfile]:
        if not user_id:
            return None
        client = self._db_client()
        if db_manager.is_connected and client:
            a_meta: Dict[str, Any] = {}
            supa_user = None
            if db_manager.admin_client:
                try:
                    u_obj = db_manager.admin_client.auth.admin.get_user_by_id(user_id)
                    if u_obj and getattr(u_obj, "user", None):
                        supa_user = u_obj.user
                        app_m = getattr(supa_user, "app_metadata", None) or {}
                        user_m = getattr(supa_user, "user_metadata", None) or {}
                        a_meta = {**user_m, **app_m}
                except Exception:
                    pass
            try:
                res = client.table("profiles").select("*").eq("id", user_id).limit(1).execute()
                if res.data:
                    return self._row_to_profile(res.data[0], app_meta=a_meta)
            except Exception:
                pass
            if supa_user is not None:
                return self._fetch_or_upsert_supabase_profile(
                    supa_user_id=str(supa_user.id),
                    email=getattr(supa_user, "email", "") or "",
                    fallback_meta=getattr(supa_user, "user_metadata", None) or {},
                    app_meta=getattr(supa_user, "app_metadata", None) or {},
                )
        for _, rec in self._mock_users.items():
            prof = rec.get("profile")
            if prof and (prof.id == user_id or prof.legacy_user_id == user_id):
                return prof
        return None

    def get_user_by_email(self, email: str) -> Optional[UserProfile]:
        if not email:
            return None
        normalized = email.strip().lower()
        client = self._db_client()
        if db_manager.is_connected and client:
            try:
                res = client.table("profiles").select("*").eq("email", normalized).limit(1).execute()
                if res.data:
                    row = res.data[0]
                    a_meta = {}
                    if db_manager.admin_client:
                        try:
                            u_obj = db_manager.admin_client.auth.admin.get_user_by_id(str(row["id"]))
                            if u_obj and getattr(u_obj, "user", None):
                                a_meta = getattr(u_obj.user, "app_metadata", None) or {}
                        except Exception:
                            pass
                    return self._row_to_profile(row, app_meta=a_meta)
            except Exception:
                pass
        rec = self._mock_users.get(normalized)
        return rec.get("profile") if rec else None

    @staticmethod
    def _sort_dt_utc(dt: Optional[datetime]) -> datetime:
        if dt is None:
            return datetime.min.replace(tzinfo=timezone.utc)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    def list_helpers(self) -> list[UserProfile]:
        """Lists all Helper accounts from Supabase (if connected) merged with local fallback."""
        helpers_by_id: Dict[str, UserProfile] = {}
        seen_emails: set[str] = set()
        client = self._db_client()
        if db_manager.is_connected and client:
            try:
                rows = client.table("profiles").select("*").execute().data or []
                rows_by_id = {str(r["id"]): r for r in rows if r.get("id")}
                auth_users: list[Any] = []
                auth_meta_map: Dict[str, Dict[str, Any]] = {}
                if db_manager.admin_client:
                    try:
                        auth_users = db_manager.admin_client.auth.admin.list_users(page=1, per_page=1000)
                    except TypeError:
                        auth_users = db_manager.admin_client.auth.admin.list_users()
                    except Exception:
                        auth_users = []
                    for u in auth_users:
                        app_m = getattr(u, "app_metadata", None) or {}
                        user_m = getattr(u, "user_metadata", None) or {}
                        auth_meta_map[str(u.id)] = {**user_m, **app_m}

                for row in rows:
                    uid = str(row["id"])
                    prof = self._row_to_profile(row, app_meta=auth_meta_map.get(uid))
                    if prof.role == UserRole.HELPER:
                        helpers_by_id[prof.id] = prof
                        seen_emails.add(prof.email.strip().lower())

                # Ensure auth users with HELPER role are visible even if profiles row is missing
                for u in auth_users:
                    uid = str(u.id)
                    if uid in helpers_by_id or uid in rows_by_id:
                        continue
                    app_m = getattr(u, "app_metadata", None) or {}
                    if str(app_m.get("role") or "").upper() == UserRole.HELPER.value:
                        prof = self._fetch_or_upsert_supabase_profile(
                            supa_user_id=uid,
                            email=getattr(u, "email", "") or "",
                            fallback_meta=getattr(u, "user_metadata", None) or {},
                            app_meta=app_m,
                        )
                        helpers_by_id[prof.id] = prof
                        seen_emails.add(prof.email.strip().lower())
            except Exception as e:
                print(f"[AuthService] list_helpers supabase error: {e}")

        for _, rec in self._mock_users.items():
            prof = rec.get("profile")
            if prof and prof.role == UserRole.HELPER:
                email_key = prof.email.strip().lower()
                if prof.id not in helpers_by_id and email_key not in seen_emails:
                    helpers_by_id[prof.id] = prof
                    seen_emails.add(email_key)

        return sorted(
            helpers_by_id.values(),
            key=lambda h: self._sort_dt_utc(h.created_at),
            reverse=True,
        )

    def sync_profile_role_columns(self, prof: UserProfile) -> None:
        """Best-effort sync of authoritative role/helper_status into public.profiles when schema columns exist."""
        client = self._db_client()
        if not (db_manager.is_connected and client):
            return
        try:
            client.table("profiles").update({
                "role": prof.role.value,
                "helper_status": prof.helper_status.value,
                "is_active": prof.is_active,
                "helper_organization": prof.helper_organization,
                "helper_specialization": prof.helper_specialization,
                "helper_bio": prof.helper_bio,
                "approved_at": prof.approved_at.isoformat() if prof.approved_at else None,
                "approved_by": prof.approved_by,
                "updated_at": prof.updated_at.isoformat() if hasattr(prof.updated_at, "isoformat") else datetime.now(timezone.utc).isoformat(),
            }).eq("id", prof.id).execute()
        except Exception as e:
            if "PGRST204" not in str(e):
                print(f"[AuthService] Supabase profiles role sync warning: {e}")

    def update_helper_status(
        self,
        helper_id: str,
        new_status: HelperStatus,
        admin_id: str,
    ) -> UserProfile:
        """Admin-only: approve, reject, activate, or deactivate a Helper account."""
        prof = self.get_user_by_id(helper_id)
        if not prof:
            raise ValueError("Helper account not found.")
        if prof.role != UserRole.HELPER:
            raise ValueError("Target user is not a Helper account.")

        if prof.helper_status == new_status:
            if new_status == HelperStatus.APPROVED and prof.is_active:
                raise HelperStatusConflictError("Helper account is already approved and active.")
            if new_status != HelperStatus.APPROVED:
                raise HelperStatusConflictError(f"Helper account is already {new_status.value}.")

        now = datetime.now(timezone.utc)
        prof.helper_status = new_status
        prof.is_active = new_status not in (HelperStatus.DEACTIVATED, HelperStatus.REJECTED)
        if new_status == HelperStatus.APPROVED:
            prof.approved_at = now
            prof.approved_by = admin_id
        prof.updated_at = now

        if db_manager.is_connected and self._db_client():
            self.sync_profile_role_columns(prof)
            # Must persist authoritative status to Supabase Auth app_metadata
            self._sync_supabase_app_metadata(prof.id, prof, raise_on_error=True)

        if prof.email in self._mock_users:
            self._mock_users[prof.email]["profile"] = prof
            self._save_users_to_disk()
        return prof

    def provision_role_account(
        self,
        email: str,
        password: str,
        full_name: str,
        phone_number: str,
        bank_name: str,
        role: UserRole,
        helper_status: HelperStatus = HelperStatus.NONE,
        helper_organization: Optional[str] = None,
        helper_specialization: Optional[str] = None,
        helper_bio: Optional[str] = None,
    ) -> UserProfile:
        """Backend-only provisioning for Admin or pre-approved demo Helper accounts."""
        normalized = email.strip().lower()

        if db_manager.is_connected and db_manager.admin_client:
            supa_u = self._find_supabase_auth_user_by_email(normalized)
            user_meta = {
                "full_name": full_name,
                "phone_number": phone_number,
                "bank_name": bank_name,
                "preferred_language": "en",
                "helper_organization": helper_organization,
                "helper_specialization": helper_specialization,
                "helper_bio": helper_bio,
            }
            app_meta = {
                "role": role.value,
                "helper_status": helper_status.value,
                "is_active": True,
                "helper_organization": helper_organization,
                "helper_specialization": helper_specialization,
                "helper_bio": helper_bio,
            }
            if not supa_u:
                res = db_manager.admin_client.auth.admin.create_user({
                    "email": normalized,
                    "password": password,
                    "email_confirm": True,
                    "user_metadata": user_meta,
                    "app_metadata": app_meta,
                })
                supa_u = res.user
            prof = self._fetch_or_upsert_supabase_profile(
                supa_user_id=str(supa_u.id),
                email=normalized,
                fallback_meta=user_meta,
                app_meta=app_meta,
            )
            prof.role = role
            prof.helper_status = helper_status
            self._sync_supabase_app_metadata(str(supa_u.id), prof)
            return prof

        existing = self.get_user_by_email(normalized)
        if existing:
            return existing

        now = datetime.now()
        prof = UserProfile(
            id=str(uuid.uuid4()),
            email=normalized,
            full_name=full_name,
            phone_number=phone_number,
            bank_name=bank_name,
            preferred_language=LanguagePreference.ENGLISH,
            role=role,
            helper_status=helper_status,
            is_active=True,
            helper_organization=helper_organization,
            helper_specialization=helper_specialization,
            helper_bio=helper_bio,
            created_at=now,
            updated_at=now,
        )
        self._mock_users[normalized] = {
            "profile": prof,
            "password_hash": self._hash_password(password),
        }
        self._save_users_to_disk()
        return prof

    def get_primary_user(self) -> Optional[UserProfile]:
        """Returns the active non-demo citizen profile if registered, or the demo profile."""
        for email, rec in self._mock_users.items():
            if email != "victim.demo@goldenhour.in" and rec.get("profile") and rec["profile"].role == UserRole.VICTIM:
                return rec["profile"]
        demo_rec = self._mock_users.get("victim.demo@goldenhour.in")
        return demo_rec.get("profile") if demo_rec else None

    def update_profile(self, user_id: str, updates: ProfileUpdateRequest) -> UserProfile:
        prof = self.get_user_by_id(user_id)
        if not prof:
            raise ValueError("User not found.")

        if updates.full_name is not None:
            prof.full_name = updates.full_name
        if updates.phone_number is not None:
            prof.phone_number = updates.phone_number
        if updates.bank_name is not None:
            prof.bank_name = updates.bank_name
        if updates.preferred_language is not None:
            prof.preferred_language = updates.preferred_language
        if updates.email_notifications is not None:
            prof.email_notifications = updates.email_notifications
        if updates.sms_notifications is not None:
            prof.sms_notifications = updates.sms_notifications
        prof.updated_at = datetime.now()

        client = self._db_client()
        if db_manager.is_connected and client:
            client.table("profiles").update({
                "full_name": prof.full_name,
                "phone_number": prof.phone_number,
                "bank_name": prof.bank_name,
                "preferred_language": prof.preferred_language.value,
                "email_notifications": prof.email_notifications,
                "sms_notifications": prof.sms_notifications,
                "updated_at": prof.updated_at.isoformat(),
            }).eq("id", prof.id).execute()

        if prof.email in self._mock_users:
            self._mock_users[prof.email]["profile"] = prof
            self._save_users_to_disk()
        return prof


auth_service = AuthService()
