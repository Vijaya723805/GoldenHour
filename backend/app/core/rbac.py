from typing import Optional
from fastapi import Header, HTTPException, status
from app.schemas.auth import UserProfile, UserRole, HelperStatus
from app.services.auth_service import auth_service


def extract_bearer_token(authorization: Optional[str] = None) -> str:
    if isinstance(authorization, str):
        return authorization.replace("Bearer ", "").strip()
    return ""


def get_authenticated_user(authorization: Optional[str] = Header(None)) -> UserProfile:
    """Verifies JWT/session and returns the backend-authoritative UserProfile."""
    token = extract_bearer_token(authorization)
    user = auth_service.get_current_user(token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Invalid or expired session.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated by an administrator.",
        )
    return user


def require_victim(authorization: Optional[str] = Header(None)) -> UserProfile:
    user = get_authenticated_user(authorization)
    if user.role != UserRole.VICTIM:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Victim role required for this action.",
        )
    return user


def require_approved_helper(authorization: Optional[str] = Header(None)) -> UserProfile:
    user = get_authenticated_user(authorization)
    if user.role != UserRole.HELPER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Helper role required for this resource.",
        )
    if user.helper_status != HelperStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Helper account is not approved (current status: {user.helper_status.value}).",
        )
    return user


def require_admin(authorization: Optional[str] = Header(None)) -> UserProfile:
    user = get_authenticated_user(authorization)
    if user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return user
