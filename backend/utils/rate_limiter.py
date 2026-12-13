"""Thread-safe in-memory sliding-window rate limiter for auth and Gemini AI endpoints."""

from collections import deque
from functools import wraps
from threading import Lock
import time

from flask import current_app, request

from backend.utils.responses import error_response

_BUCKETS: dict[str, deque[float]] = {}
_LOCK = Lock()


def reset_rate_limits() -> None:
    """Clear all in-memory rate limit buckets (for tests)."""
    with _LOCK:
        _BUCKETS.clear()


def _client_key(key_prefix: str) -> str:
    forwarded = (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    remote_ip = forwarded or request.remote_addr or "local"
    return f"{key_prefix}:{remote_ip}"


def rate_limit(limit: int, window_seconds: int = 60, key_prefix: str = "api"):
    """Throttle requests exceeding `limit` within `window_seconds` per client IP."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(*args, **kwargs):
            enabled = bool(current_app.config.get("RATELIMIT_ENABLED", True))
            if current_app.config.get("TESTING") and not current_app.config.get("RATELIMIT_ENABLED_IN_TESTING"):
                enabled = False

            if not enabled:
                return view_func(*args, **kwargs)

            now = time.monotonic()
            cutoff = now - window_seconds
            bucket_key = _client_key(key_prefix)

            with _LOCK:
                dq = _BUCKETS.setdefault(bucket_key, deque())
                while dq and dq[0] <= cutoff:
                    dq.popleft()
                if len(dq) >= limit:
                    retry_after = max(1, int(window_seconds - (now - dq[0])))
                    resp, status_code = error_response(
                        message="Too many requests. Please slow down and try again shortly.",
                        status_code=429,
                        code="RATE_LIMIT_EXCEEDED",
                        details={"retry_after_seconds": retry_after},
                    )
                    resp.headers["Retry-After"] = str(retry_after)
                    return resp, status_code
                dq.append(now)

            return view_func(*args, **kwargs)

        return wrapper

    return decorator
