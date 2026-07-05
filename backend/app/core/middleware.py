"""
HTTP middleware stack.

- RequestContextMiddleware: request-ID generation + timing + access log
- SecurityHeadersMiddleware: standard hardening headers
- RateLimitMiddleware: sliding-window in-memory limiter
  (interface designed so a Redis backend can be dropped in for
  multi-instance deployments — see RateLimitBackend)
"""
from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from typing import Deque, Protocol

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import settings
from app.core.logging import get_logger, request_id_ctx

log = get_logger("http")


# ── Request context / access logging ───────────────────────────────

class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request_id_ctx.set(rid)
        start = time.perf_counter()

        response = await call_next(request)

        duration_ms = round((time.perf_counter() - start) * 1000, 1)
        response.headers["X-Request-ID"] = rid
        if not request.url.path.startswith(("/static", "/assets", "/health")):
            log.info(
                "%s %s → %s (%sms)",
                request.method, request.url.path, response.status_code, duration_ms,
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
        return response


# ── Security headers ───────────────────────────────────────────────

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if settings.is_production:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response


# ── Rate limiting ──────────────────────────────────────────────────

class RateLimitBackend(Protocol):
    """Swap InMemoryRateLimiter for a Redis implementation in multi-instance deployments."""
    def is_allowed(self, key: str, limit: int, window: int) -> tuple[bool, int]: ...


class InMemoryRateLimiter:
    """Sliding-window limiter. O(1) amortized; prunes lazily."""

    def __init__(self):
        self._hits: dict[str, Deque[float]] = defaultdict(deque)

    def is_allowed(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        now = time.monotonic()
        q = self._hits[key]
        cutoff = now - window
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= limit:
            retry_after = int(q[0] + window - now) + 1
            return False, retry_after
        q.append(now)
        return True, 0


_limiter = InMemoryRateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if not settings.rate_limit_enabled:
            return await call_next(request)
        path = request.url.path
        if path.startswith(("/static", "/assets", "/health", "/ws")):
            return await call_next(request)

        client = request.client.host if request.client else "unknown"

        # Stricter budget for authentication endpoints (brute-force defense)
        if path.endswith("/auth/login"):
            limit, window = settings.rate_limit_login_requests, settings.rate_limit_window_seconds
            key = f"login:{client}"
        else:
            limit, window = settings.rate_limit_requests, settings.rate_limit_window_seconds
            key = f"api:{client}"

        allowed, retry_after = _limiter.is_allowed(key, limit, window)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"error": {"code": "RATE_LIMITED",
                                   "message": "Too many requests, slow down",
                                   "request_id": request_id_ctx.get()}},
                headers={"Retry-After": str(retry_after)},
            )
        return await call_next(request)
