"""In-memory sliding-window rate limiter for authentication and sensitive endpoints."""

from collections import defaultdict, deque
import math
import threading
import time

from fastapi import Depends, Request, status

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException


class SlidingWindowRateLimiter:
    """Thread-safe per-key sliding window rate limiter."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        """Clear recorded hits (primarily for isolated test runs)."""
        with self._lock:
            self._hits.clear()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int, int]:
        """Record an attempt and return (allowed, remaining, reset_epoch_seconds)."""
        now = time.time()
        cutoff = now - window_seconds

        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                oldest = bucket[0]
                retry_after = max(1, math.ceil(oldest + window_seconds - now))
                return False, 0, int(now + retry_after)

            bucket.append(now)
            remaining = max(0, limit - len(bucket))
            reset_at = int(now + window_seconds)
            return True, remaining, reset_at


auth_rate_limiter = SlidingWindowRateLimiter()
ai_rate_limiter = SlidingWindowRateLimiter()


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit_auth(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Enforce per-IP rate limit on authentication endpoints."""
    if not settings.rate_limit_enabled:
        return

    client_ip = _extract_client_ip(request)
    key = f"auth:{request.url.path}:{client_ip}"
    limit = max(1, settings.auth_rate_limit_per_minute)
    allowed, remaining, reset_at = auth_rate_limiter.check(key=key, limit=limit, window_seconds=60)

    request.state.rate_limit_headers = {
        "X-RateLimit-Limit": str(limit),
        "X-RateLimit-Remaining": str(remaining),
        "X-RateLimit-Reset": str(reset_at),
    }

    if not allowed:
        retry_after = max(1, reset_at - int(time.time()))
        request.state.rate_limit_headers["Retry-After"] = str(retry_after)
        raise AppException(
            code="RATE_LIMIT_EXCEEDED",
            message="Too many authentication attempts. Please wait and try again.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details=[{"field": "rate_limit", "issue": f"Retry after {retry_after} seconds."}],
        )


def rate_limit_ai(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Enforce hourly rate limit on expensive Gemini-backed career coaching endpoints."""
    if not settings.rate_limit_enabled:
        return

    user_key = getattr(request.state, "user_id", None) or _extract_client_ip(request)
    key = f"ai:{user_key}"
    limit = max(1, settings.ai_rate_limit_per_hour)
    allowed, remaining, reset_at = ai_rate_limiter.check(
        key=key, limit=limit, window_seconds=3600
    )

    request.state.rate_limit_headers = {
        "X-RateLimit-Limit": str(limit),
        "X-RateLimit-Remaining": str(remaining),
        "X-RateLimit-Reset": str(reset_at),
    }

    if not allowed:
        retry_after = max(1, reset_at - int(time.time()))
        request.state.rate_limit_headers["Retry-After"] = str(retry_after)
        raise AppException(
            code="RATE_LIMIT_EXCEEDED",
            message="AI coaching rate limit reached. Please wait before sending another request.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details=[{"field": "rate_limit", "issue": f"Retry after {retry_after} seconds."}],
        )
