import threading
import time
from collections import defaultdict, deque
from typing import Callable, Deque, Dict, Optional

from fastapi import Header, HTTPException, Request, Response, status

from app.core.config import settings
from app.services.audit_service import audit_service


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter returning HTTP 429 on abuse."""

    def __init__(self):
        self._lock = threading.Lock()
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)

    def reset(self, scope: Optional[str] = None) -> None:
        with self._lock:
            if scope is None:
                self._buckets.clear()
            else:
                keys = [k for k in self._buckets if k.startswith(f"{scope}:")]
                for k in keys:
                    self._buckets.pop(k, None)

    def check_and_record(
        self, scope: str, identifier: str, limit: int, window_seconds: int
    ) -> Dict[str, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        key = f"{scope}:{identifier}"

        with self._lock:
            dq = self._buckets[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()

            count = len(dq)
            if count >= limit:
                retry_after = max(1, int(dq[0] + window_seconds - now) + 1)
                return {
                    "allowed": False,
                    "limit": limit,
                    "remaining": 0,
                    "retry_after": retry_after,
                }

            dq.append(now)
            return {
                "allowed": True,
                "limit": limit,
                "remaining": max(0, limit - (count + 1)),
                "retry_after": 0,
            }


rate_limiter = SlidingWindowRateLimiter()


def _resolve_client_key(request: Request, authorization: Optional[str]) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        ip = forwarded.split(",", 1)[0].strip()
    elif request.client and request.client.host:
        ip = request.client.host
    else:
        ip = "unknown"

    token_hint = ""
    if isinstance(authorization, str) and authorization.strip():
        raw_t = authorization.replace("Bearer ", "").strip()
        if raw_t:
            token_hint = f":tok_{hash(raw_t) & 0xFFFFFFFF:x}"

    return f"{ip}{token_hint}"


def rate_limit(
    scope: str,
    max_requests_attr: str,
    window_seconds: Optional[int] = None,
) -> Callable:
    """FastAPI dependency enforcing configurable sliding-window rate limits per endpoint."""

    def _dependency(
        request: Request,
        response: Response,
        authorization: Optional[str] = Header(None),
    ) -> None:
        if not settings.RATE_LIMIT_ENABLED:
            return None

        limit = int(getattr(settings, max_requests_attr, 20))
        window = int(window_seconds or settings.RATE_LIMIT_WINDOW_SECONDS)
        if limit <= 0:
            return None

        ident = _resolve_client_key(request, authorization)
        outcome = rate_limiter.check_and_record(scope, ident, limit, window)

        response.headers["X-RateLimit-Limit"] = str(outcome["limit"])
        response.headers["X-RateLimit-Remaining"] = str(outcome["remaining"])

        if not outcome["allowed"]:
            audit_service.record_event(
                actor_user_id=ident.split(":", 1)[0],
                actor_role="ANONYMOUS",
                action="RATE_LIMIT_EXCEEDED",
                resource_type="endpoint",
                resource_id=f"{request.method} {request.url.path}",
                result="RATE_LIMITED",
                metadata={
                    "scope": scope,
                    "limit": outcome["limit"],
                    "window_seconds": window,
                    "retry_after": outcome["retry_after"],
                },
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Rate limit exceeded for {scope.replace('_', ' ')}. "
                    f"Please retry after {outcome['retry_after']} second(s)."
                ),
                headers={
                    "Retry-After": str(outcome["retry_after"]),
                    "X-RateLimit-Limit": str(outcome["limit"]),
                    "X-RateLimit-Remaining": "0",
                },
            )
        return None

    return _dependency
