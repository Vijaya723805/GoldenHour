from typing import Optional
from fastapi import Header, HTTPException, Query, Request, status
from app.schemas.auth import HelperStatus, UserProfile, UserRole
from app.services.audit_service import audit_service
from app.services.auth_service import auth_service


def extract_bearer_token(authorization: Optional[str] = None) -> str:
    if isinstance(authorization, str):
        return authorization.replace("Bearer ", "").strip()
    return ""


def _record_access_denial(
    *,
    user: Optional[UserProfile],
    action: str,
    resource_type: str,
    resource_id: Optional[str],
    reason: str,
) -> None:
    audit_service.record_event(
        actor_user_id=user.id if user else "anonymous",
        actor_role=user.role.value if user else "ANONYMOUS",
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        result="DENIED",
        metadata={"reason": reason},
    )


def get_authenticated_user(
    request: Request,
    authorization: Optional[str] = Header(None),
) -> UserProfile:
    """Verifies JWT/session and returns the backend-authoritative UserProfile."""
    token = extract_bearer_token(authorization)
    user = auth_service.get_current_user(token)
    if not user:
        _record_access_denial(
            user=None,
            action="AUTH_UNAUTHENTICATED_ACCESS",
            resource_type="endpoint",
            resource_id=f"{request.method} {request.url.path}",
            reason="Missing, invalid, or expired session token",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Invalid or expired session.",
        )
    if not user.is_active:
        _record_access_denial(
            user=user,
            action="ACCESS_DENIED_INACTIVE_ACCOUNT",
            resource_type="endpoint",
            resource_id=f"{request.method} {request.url.path}",
            reason="Account deactivated",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated by an administrator.",
        )
    return user


def get_authenticated_user_header_or_query(
    request: Request,
    token: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
) -> UserProfile:
    auth_token = (token or "").strip() or extract_bearer_token(authorization)
    user = auth_service.get_current_user(auth_token)
    if not user:
        _record_access_denial(
            user=None,
            action="AUTH_UNAUTHENTICATED_ACCESS",
            resource_type="endpoint",
            resource_id=f"{request.method} {request.url.path}",
            reason="Missing or invalid session token",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Invalid or expired session.",
        )
    if not user.is_active:
        _record_access_denial(
            user=user,
            action="ACCESS_DENIED_INACTIVE_ACCOUNT",
            resource_type="endpoint",
            resource_id=f"{request.method} {request.url.path}",
            reason="Account deactivated",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated by an administrator.",
        )
    return user


def require_victim(
    request: Request,
    authorization: Optional[str] = Header(None),
) -> UserProfile:
    user = get_authenticated_user(request, authorization)
    if user.role != UserRole.VICTIM:
        _record_access_denial(
            user=user,
            action="ROLE_ACCESS_DENIED",
            resource_type="victim_endpoint",
            resource_id=f"{request.method} {request.url.path}",
            reason=f"Role {user.role.value} cannot access VICTIM resource",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Victim role required for this action.",
        )
    return user


def require_victim_header_or_query(
    request: Request,
    token: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
) -> UserProfile:
    user = get_authenticated_user_header_or_query(request, token=token, authorization=authorization)
    if user.role != UserRole.VICTIM:
        _record_access_denial(
            user=user,
            action="ROLE_ACCESS_DENIED",
            resource_type="victim_endpoint",
            resource_id=f"{request.method} {request.url.path}",
            reason=f"Role {user.role.value} cannot access VICTIM resource",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Victim role required for this action.",
        )
    return user


def require_approved_helper(
    request: Request,
    authorization: Optional[str] = Header(None),
) -> UserProfile:
    user = get_authenticated_user(request, authorization)
    if user.role != UserRole.HELPER:
        _record_access_denial(
            user=user,
            action="ROLE_ACCESS_DENIED",
            resource_type="helper_endpoint",
            resource_id=f"{request.method} {request.url.path}",
            reason=f"Role {user.role.value} cannot access HELPER resource",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Helper role required for this resource.",
        )
    if user.helper_status != HelperStatus.APPROVED:
        _record_access_denial(
            user=user,
            action="UNAPPROVED_HELPER_ACCESS_DENIED",
            resource_type="helper_endpoint",
            resource_id=f"{request.method} {request.url.path}",
            reason=f"Helper status is {user.helper_status.value}",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Helper account is not approved (current status: {user.helper_status.value}).",
        )
    return user


def require_approved_helper_header_or_query(
    request: Request,
    token: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
) -> UserProfile:
    user = get_authenticated_user_header_or_query(request, token=token, authorization=authorization)
    if user.role != UserRole.HELPER or user.helper_status != HelperStatus.APPROVED:
        _record_access_denial(
            user=user,
            action="ROLE_ACCESS_DENIED",
            resource_type="helper_endpoint",
            resource_id=f"{request.method} {request.url.path}",
            reason=f"Approved helper required (role={user.role.value}, status={user.helper_status.value})",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Approved Helper privileges required for this resource.",
        )
    return user


def require_admin(
    request: Request,
    authorization: Optional[str] = Header(None),
) -> UserProfile:
    user = get_authenticated_user(request, authorization)
    if user.role != UserRole.ADMIN:
        _record_access_denial(
            user=user,
            action="ROLE_ACCESS_DENIED",
            resource_type="admin_endpoint",
            resource_id=f"{request.method} {request.url.path}",
            reason=f"Role {user.role.value} cannot access ADMIN resource",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return user


def require_admin_header_or_query(
    request: Request,
    token: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
) -> UserProfile:
    user = get_authenticated_user_header_or_query(request, token=token, authorization=authorization)
    if user.role != UserRole.ADMIN:
        _record_access_denial(
            user=user,
            action="ROLE_ACCESS_DENIED",
            resource_type="admin_endpoint",
            resource_id=f"{request.method} {request.url.path}",
            reason=f"Role {user.role.value} cannot access ADMIN resource",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return user


def verify_victim_case_ownership(case_id: str, user: UserProfile, action_label: str = "CASE_ACCESS"):
    """Ensures the authenticated victim owns `case_id`; returns 403 on cross-victim access, 404 if missing."""
    from app.services.dashboard_service import dashboard_service

    case = dashboard_service.get_case_detail(case_id, user.id)
    if case is not None:
        return case

    if dashboard_service.case_exists(case_id):
        _record_access_denial(
            user=user,
            action="CROSS_VICTIM_ACCESS_DENIED",
            resource_type="fraud_case",
            resource_id=case_id,
            reason=f"Attempted {action_label} on another victim's case",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you are not authorised to access this fraud case.",
        )

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Case '{case_id}' not found.",
    )
