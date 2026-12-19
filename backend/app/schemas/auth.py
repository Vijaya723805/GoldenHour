from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from enum import Enum

EMAIL_REGEX = r"^[\w\.\+\-]+@[a-zA-Z0-9\.\-]+\.[a-zA-Z]{2,}$"

class LanguagePreference(str, Enum):
    ENGLISH = "en"
    TELUGU = "te"
    HINDI = "hi"


class UserRole(str, Enum):
    VICTIM = "VICTIM"
    HELPER = "HELPER"
    ADMIN = "ADMIN"


class HelperStatus(str, Enum):
    NONE = "NONE"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    DEACTIVATED = "DEACTIVATED"


class UserProfile(BaseModel):
    id: str
    email: str
    full_name: str
    phone_number: str
    bank_name: str
    preferred_language: LanguagePreference = LanguagePreference.ENGLISH
    role: UserRole = UserRole.VICTIM
    helper_status: HelperStatus = HelperStatus.NONE
    is_active: bool = True
    helper_organization: Optional[str] = None
    helper_specialization: Optional[str] = None
    helper_bio: Optional[str] = None
    approved_at: Optional[datetime] = None
    approved_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    email_notifications: bool = True
    sms_notifications: bool = True
    legacy_user_id: Optional[str] = None
    needs_password_reset: bool = False


class UserRegisterRequest(BaseModel):
    email: str = Field(..., pattern=EMAIL_REGEX)
    password: str = Field(..., min_length=8, description="Minimum 8 characters")
    full_name: str = Field(..., min_length=2, max_length=100)
    phone_number: str = Field(..., pattern=r"^\+?[0-9]{10,13}$")
    bank_name: str = Field(..., min_length=2, max_length=100)
    preferred_language: LanguagePreference = LanguagePreference.ENGLISH
    role: UserRole = UserRole.VICTIM
    helper_organization: Optional[str] = Field(None, max_length=120)
    helper_specialization: Optional[str] = Field(None, max_length=120)
    helper_bio: Optional[str] = Field(None, max_length=500)


class UserLoginRequest(BaseModel):
    email: str = Field(..., pattern=EMAIL_REGEX)
    password: str = Field(..., min_length=6)
    selected_role: Optional[UserRole] = None


class UserAuthResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    user: UserProfile


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., pattern=EMAIL_REGEX)
    redirect_to: Optional[str] = None


class ResetPasswordRequest(BaseModel):
    access_token: str = Field(..., min_length=10)
    new_password: str = Field(..., min_length=8)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone_number: Optional[str] = Field(None, pattern=r"^\+?[0-9]{10,13}$")
    bank_name: Optional[str] = Field(None, min_length=2, max_length=100)
    preferred_language: Optional[LanguagePreference] = None
    email_notifications: Optional[bool] = None
    sms_notifications: Optional[bool] = None
