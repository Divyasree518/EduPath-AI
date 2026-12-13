"""JWT token management, input validators, and route protection helpers."""

from datetime import datetime, timedelta, timezone
from functools import wraps
import json
import re
from threading import Lock
import uuid

from flask import current_app, g, request
import jwt

from backend.utils.responses import APIError
from database.db import execute_query

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

# Thread-safe in-memory revocation registry keyed by JWT ID (jti) -> expiration epoch
_REVOKED_TOKENS: dict[str, int] = {}
_REVOKED_LOCK = Lock()


def validate_email_format(email: str) -> bool:
    """Return True if the email matches a standard email format."""
    if not email or len(email) > 190:
        return False
    return bool(EMAIL_REGEX.match(email.strip()))


def validate_password_strength(password: str) -> tuple[bool, str | None]:
    """Validate minimum password security rules."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 128:
        return False, "Password must not exceed 128 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return False, "Password must include at least one letter and one number."
    return True, None


def get_jwt_secret() -> str:
    """Resolve JWT signing secret from Flask config loaded via .env."""
    secret = (current_app.config.get("JWT_SECRET_KEY") or "").strip()
    if not secret:
        raise APIError(
            "JWT signing secret is not configured.",
            status_code=500,
            code="AUTH_CONFIG_ERROR",
        )
    return secret


def _prune_expired_revocations(now_ts: int) -> None:
    expired = [jti for jti, exp in _REVOKED_TOKENS.items() if exp <= now_ts]
    for jti in expired:
        _REVOKED_TOKENS.pop(jti, None)


def revoke_token(jti: str, exp: int | None = None) -> None:
    """Mark a JWT ID as revoked until its expiration timestamp."""
    if not jti:
        return
    now_ts = int(datetime.now(timezone.utc).timestamp())
    expiry = int(exp) if exp is not None else now_ts + 86400
    with _REVOKED_LOCK:
        _prune_expired_revocations(now_ts)
        _REVOKED_TOKENS[jti] = expiry


def is_token_revoked(jti: str | None) -> bool:
    """Check whether a JWT ID has been logged out / revoked."""
    if not jti:
        return False
    now_ts = int(datetime.now(timezone.utc).timestamp())
    with _REVOKED_LOCK:
        _prune_expired_revocations(now_ts)
        return jti in _REVOKED_TOKENS


def clear_revoked_tokens() -> None:
    """Clear revoked tokens (used in automated tests)."""
    with _REVOKED_LOCK:
        _REVOKED_TOKENS.clear()


def create_access_token(user: dict) -> tuple[str, int]:
    """Create a signed JWT access token for an authenticated user."""
    secret = get_jwt_secret()
    algorithm = current_app.config.get("JWT_ALGORITHM", "HS256")
    exp_minutes = int(current_app.config.get("JWT_EXPIRATION_MINUTES", 1440))

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=exp_minutes)

    payload = {
        "sub": str(user["id"]),
        "email": user["email"],
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, secret, algorithm=algorithm)
    return token, exp_minutes * 60


def extract_bearer_token() -> str:
    """Extract JWT token from the Authorization Bearer header."""
    auth_header = request.headers.get("Authorization", "").strip()
    if not auth_header:
        raise APIError(
            "Authentication required. Missing Authorization header.",
            status_code=401,
            code="UNAUTHORIZED",
        )
    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise APIError(
            "Invalid Authorization header format. Expected 'Bearer <token>'.",
            status_code=401,
            code="INVALID_TOKEN_FORMAT",
        )
    return parts[1]


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""
    secret = get_jwt_secret()
    algorithm = current_app.config.get("JWT_ALGORITHM", "HS256")
    try:
        payload = jwt.decode(token, secret, algorithms=[algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise APIError("Authentication token has expired.", status_code=401, code="TOKEN_EXPIRED") from exc
    except jwt.InvalidTokenError as exc:
        raise APIError("Invalid authentication token.", status_code=401, code="INVALID_TOKEN") from exc

    if is_token_revoked(payload.get("jti")):
        raise APIError("Authentication token has been revoked. Please log in again.", status_code=401, code="TOKEN_REVOKED")

    return payload


def fetch_safe_user_by_id(user_id: int) -> dict | None:
    """Load non-sensitive user profile fields from MySQL using a parameterized query."""
    row = execute_query(
        """
        SELECT
            u.id,
            u.full_name,
            u.email,
            u.degree,
            u.semester,
            u.cgpa,
            u.skills,
            u.target_role_id,
            cr.title AS target_role,
            u.created_at,
            u.updated_at
        FROM users u
        LEFT JOIN career_roles cr ON u.target_role_id = cr.id
        WHERE u.id = %s
        LIMIT 1
        """,
        (user_id,),
        fetch_one=True,
    )
    if not row:
        return None
    return _serialize_user_row(row)


def _parse_json_field(value, default):
    if value is None:
        return default
    if isinstance(value, (list, dict)):
        return value
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8", errors="ignore")
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return default
    return default


def _compute_profile_completion(row: dict, skills: list) -> int:
    """Compute genuine profile completeness percentage from populated MySQL columns."""
    checks = [
        bool((row.get("full_name") or "").strip()),
        bool((row.get("email") or "").strip()),
        bool((row.get("degree") or "").strip()),
        bool((row.get("semester") or "").strip()),
        row.get("cgpa") is not None and float(row.get("cgpa") or 0) > 0,
        bool(row.get("target_role_id")),
        len(skills) > 0,
    ]
    return round((sum(1 for flag in checks if flag) / len(checks)) * 100)


def _serialize_user_row(row: dict) -> dict:
    """Format DB user fields safely for JSON serialization (never includes password_hash)."""
    created_at = row.get("created_at")
    updated_at = row.get("updated_at")
    raw_skills = _parse_json_field(row.get("skills"), [])
    if isinstance(raw_skills, dict):
        skills = [str(k) for k in raw_skills.keys()]
    elif isinstance(raw_skills, list):
        skills = [str(s).strip() for s in raw_skills if str(s).strip()]
    else:
        skills = []

    return {
        "id": int(row["id"]),
        "full_name": row["full_name"],
        "email": row["email"],
        "degree": row.get("degree") or "",
        "semester": row.get("semester") or "",
        "cgpa": float(row["cgpa"]) if row.get("cgpa") is not None else 0.0,
        "skills": skills,
        "target_role_id": row.get("target_role_id"),
        "target_role": row.get("target_role") or "",
        "profile_completion_pct": _compute_profile_completion(row, skills),
        "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else created_at,
        "updated_at": updated_at.isoformat() if hasattr(updated_at, "isoformat") else updated_at,
    }


def token_required(view_func):
    """Protect Flask endpoints by validating the Bearer JWT and loading the MySQL user."""

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        token = extract_bearer_token()
        payload = decode_access_token(token)
        try:
            user_id = int(payload["sub"])
        except (KeyError, TypeError, ValueError) as exc:
            raise APIError("Invalid token subject claim.", status_code=401, code="INVALID_TOKEN") from exc

        user = fetch_safe_user_by_id(user_id)
        if not user:
            raise APIError("Authenticated user account no longer exists.", status_code=401, code="USER_NOT_FOUND")

        g.current_user = user
        g.token_payload = payload
        return view_func(*args, **kwargs)

    return wrapper
