from typing import Any, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status
from app.core.rate_limit import rate_limit
from app.core.rbac import extract_bearer_token, get_authenticated_user
from app.schemas.auth import (
    ForgotPasswordRequest,
    ProfileUpdateRequest,
    ResetPasswordRequest,
    UserAuthResponse,
    UserLoginRequest,
    UserProfile,
    UserRegisterRequest,
)
from app.schemas.common import ApiResponse
from app.services.audit_service import audit_service
from app.services.auth_service import (
    EmailAlreadyExistsError,
    LegacyRecoveryRequiredError,
    RoleAccessDeniedError,
    auth_service,
)

router = APIRouter()


@router.post(
    "/register",
    response_model=ApiResponse[UserProfile],
    dependencies=[Depends(rate_limit("auth_register", "RATE_LIMIT_REGISTER_MAX", 300))],
)
def register_user(req: UserRegisterRequest):
    try:
        profile = auth_service.register(req)
        audit_service.record_event(
            actor_user_id=profile.id,
            actor_role=profile.role.value,
            action="AUTH_REGISTER",
            resource_type="user_account",
            resource_id=profile.id,
            result="SUCCESS",
            metadata={"registered_role": profile.role.value, "helper_status": profile.helper_status.value},
        )
        msg = (
            "Helper account registered and awaiting Admin approval."
            if profile.role.value == "HELPER"
            else "User account created successfully."
        )
        return ApiResponse(
            success=True,
            message=msg,
            data=profile,
        )
    except RoleAccessDeniedError as e:
        audit_service.record_event(
            actor_user_id=req.email.strip().lower(),
            actor_role="ANONYMOUS",
            action="AUTH_ROLE_ESCALATION_BLOCKED",
            resource_type="user_account",
            resource_id=req.role.value,
            result="DENIED",
            metadata={"email": req.email.strip().lower(), "attempted_role": req.role.value},
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except EmailAlreadyExistsError as e:
        audit_service.record_event(
            actor_user_id=req.email.strip().lower(),
            actor_role="ANONYMOUS",
            action="AUTH_REGISTER_DUPLICATE",
            resource_type="user_account",
            result="FAILED",
            metadata={"email": req.email.strip().lower()},
        )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post(
    "/login",
    response_model=ApiResponse[UserAuthResponse],
    dependencies=[Depends(rate_limit("auth_login", "RATE_LIMIT_LOGIN_MAX", 60))],
)
def login_user(req: UserLoginRequest):
    try:
        auth_data = auth_service.login(req)
        user: UserProfile = auth_data["user"]
        audit_service.record_event(
            actor_user_id=user.id,
            actor_role=user.role.value,
            action="AUTH_LOGIN_SUCCESS",
            resource_type="session",
            resource_id=user.id,
            result="SUCCESS",
            metadata={"email": user.email, "role": user.role.value},
        )
        response_obj = UserAuthResponse(
            access_token=auth_data["access_token"],
            refresh_token=auth_data.get("refresh_token"),
            token_type=auth_data["token_type"],
            user=user,
        )
        return ApiResponse(
            success=True,
            message="Login successful.",
            data=response_obj,
        )
    except (LegacyRecoveryRequiredError, RoleAccessDeniedError) as e:
        audit_service.record_event(
            actor_user_id=req.email.strip().lower(),
            actor_role=req.selected_role.value if req.selected_role else "ANONYMOUS",
            action="AUTH_LOGIN_DENIED",
            resource_type="session",
            result="DENIED",
            metadata={"email": req.email.strip().lower(), "reason": str(e)},
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        audit_service.record_event(
            actor_user_id=req.email.strip().lower(),
            actor_role="ANONYMOUS",
            action="AUTH_LOGIN_FAILED",
            resource_type="session",
            result="FAILED",
            metadata={"email": req.email.strip().lower()},
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))


@router.post("/logout", response_model=ApiResponse[bool])
def logout_user(authorization: Optional[str] = Header(None)):
    token = extract_bearer_token(authorization)
    user = auth_service.get_current_user(token) if token else None
    auth_service.logout(token)
    if user:
        audit_service.record_event(
            actor_user_id=user.id,
            actor_role=user.role.value,
            action="AUTH_LOGOUT",
            resource_type="session",
            resource_id=user.id,
            result="SUCCESS",
        )
    return ApiResponse(success=True, message="Logged out successfully.", data=True)


@router.post(
    "/forgot-password",
    response_model=ApiResponse[bool],
    dependencies=[Depends(rate_limit("auth_password_reset", "RATE_LIMIT_PASSWORD_RESET_MAX", 300))],
)
def forgot_password(req: ForgotPasswordRequest):
    try:
        auth_service.forgot_password(req.email, req.redirect_to)
        audit_service.record_event(
            actor_user_id=req.email.strip().lower(),
            actor_role="ANONYMOUS",
            action="AUTH_PASSWORD_RESET_REQUEST",
            resource_type="user_account",
            result="SUCCESS",
            metadata={"email": req.email.strip().lower()},
        )
        return ApiResponse(
            success=True,
            message="If an account exists for this email, a password reset link has been sent.",
            data=True,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post(
    "/reset-password",
    response_model=ApiResponse[bool],
    dependencies=[Depends(rate_limit("auth_password_reset", "RATE_LIMIT_PASSWORD_RESET_MAX", 300))],
)
def reset_password(req: ResetPasswordRequest):
    try:
        auth_service.reset_password(req.access_token, req.new_password)
        audit_service.record_event(
            actor_user_id="password_reset_token_holder",
            actor_role="SYSTEM",
            action="AUTH_PASSWORD_RESET_COMPLETED",
            resource_type="user_account",
            result="SUCCESS",
        )
        return ApiResponse(
            success=True,
            message="Password updated successfully. You can now sign in with your new password.",
            data=True,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/me", response_model=ApiResponse[UserProfile])
def get_current_user_profile(user: UserProfile = Depends(get_authenticated_user)):
    return ApiResponse(
        success=True,
        message="User profile retrieved.",
        data=user,
    )


@router.put("/profile", response_model=ApiResponse[UserProfile])
def update_profile(
    updates: ProfileUpdateRequest,
    user: UserProfile = Depends(get_authenticated_user),
):
    try:
        updated = auth_service.update_profile(user.id, updates)
        audit_service.record_event(
            actor_user_id=user.id,
            actor_role=user.role.value,
            action="AUTH_PROFILE_UPDATED",
            resource_type="user_account",
            resource_id=user.id,
            result="SUCCESS",
        )
        return ApiResponse(
            success=True,
            message="Profile updated successfully.",
            data=updated,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
