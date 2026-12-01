"""Authentication, tenant-isolation, RBAC, and rate-limiting dependencies for FastAPI."""

from __future__ import annotations

import hmac
import time
import uuid
from collections import defaultdict, deque
from threading import Lock
from typing import Annotated

from fastapi import Header, Request, status

from app.core.config import get_settings
from app.core.errors import AppError

_ADMIN_ROLES = frozenset({"OWNER", "ADMIN"})


def _extract_api_key(
    x_scanner_api_key: str | None, authorization: str | None
) -> str | None:
    if x_scanner_api_key:
        return x_scanner_api_key.strip()
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


async def verify_internal_api_key(
    x_scanner_api_key: Annotated[str | None, Header(alias="X-Scanner-Api-Key")] = None,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> str:
    """Verify service-to-service credentials on protected Scanner API routes."""
    settings = get_settings()
    provided = _extract_api_key(x_scanner_api_key, authorization)
    expected = settings.effective_scanner_api_key
    if not provided or not hmac.compare_digest(provided, expected):
        raise AppError(
            message="Unauthorized: missing or invalid scanner API credentials.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return provided


async def require_tenant_id(
    x_company_id: Annotated[uuid.UUID | None, Header(alias="X-Company-Id")] = None,
) -> uuid.UUID:
    """Require a valid X-Company-Id tenant header on every tenant-scoped request."""
    if x_company_id is None:
        raise AppError(
            message="Unauthorized: missing required X-Company-Id tenant header.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return x_company_id


def enforce_tenant_match(
    target_company_id: uuid.UUID, header_company_id: uuid.UUID
) -> None:
    """Verify that the path/payload company_id matches the authenticated tenant header."""
    if header_company_id != target_company_id:
        raise AppError(
            message="Access denied: organization mismatch.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


async def require_admin_role(
    x_user_role: Annotated[str | None, Header(alias="X-User-Role")] = None,
) -> str:
    """Require OWNER or ADMIN role for privileged scanner endpoints."""
    normalized = (x_user_role or "").strip().upper()
    if normalized not in _ADMIN_ROLES:
        raise AppError(
            message="Forbidden: administrator privileges required.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return normalized


class InMemorySlidingWindowLimiter:
    """Thread-safe sliding window rate limiter for scan and heavy API endpoints."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(bucket[0] + window_seconds - now) + 1)
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


scan_rate_limiter = InMemorySlidingWindowLimiter()


async def enforce_scan_rate_limit(
    request: Request,
    x_company_id: Annotated[uuid.UUID | None, Header(alias="X-Company-Id")] = None,
) -> None:
    """Apply per-tenant / per-IP rate limiting on scan execution endpoints."""
    settings = get_settings()
    if not settings.RATE_LIMIT_ENABLED:
        return
    client_host = request.client.host if request.client else "unknown"
    key = f"scan:{x_company_id or client_host}"
    allowed, retry_after = scan_rate_limiter.check(
        key, limit=settings.SCAN_RATE_LIMIT_PER_MINUTE, window_seconds=60
    )
    if not allowed:
        raise AppError(
            message="Rate limit exceeded for scan execution. Please retry shortly.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details={"retry_after_seconds": retry_after},
        )
