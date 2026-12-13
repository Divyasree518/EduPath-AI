"""Authentication business logic backed by MySQL, Werkzeug, and JWT."""

from werkzeug.security import check_password_hash, generate_password_hash

from backend.utils.auth_helpers import (
    create_access_token,
    fetch_safe_user_by_id,
    revoke_token,
    validate_email_format,
    validate_password_strength,
)
from backend.utils.responses import APIError
from database.db import execute_query, execute_write


def register_user(data: dict) -> dict:
    """Validate input, hash password, persist user in MySQL, and return safe user + JWT."""
    if not isinstance(data, dict):
        raise APIError("Request body must be a valid JSON object.", status_code=400, code="INVALID_PAYLOAD")

    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""
    degree = (data.get("degree") or "").strip() or None
    semester = (data.get("semester") or "").strip() or None

    if not full_name or len(full_name) < 2 or len(full_name) > 120:
        raise APIError(
            "Full name must be between 2 and 120 characters.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    if not validate_email_format(email):
        raise APIError(
            "Please enter a valid email address.",
            status_code=400,
            code="INVALID_EMAIL",
        )

    if password != confirm_password:
        raise APIError(
            "Password and confirm password do not match.",
            status_code=400,
            code="PASSWORD_MISMATCH",
        )

    is_strong, pw_error = validate_password_strength(password)
    if not is_strong:
        raise APIError(pw_error, status_code=400, code="WEAK_PASSWORD")

    existing = execute_query(
        "SELECT id FROM users WHERE email = %s LIMIT 1",
        (email,),
        fetch_one=True,
    )
    if existing:
        raise APIError(
            "An account with this email address already exists.",
            status_code=409,
            code="EMAIL_ALREADY_EXISTS",
        )

    default_role = execute_query(
        "SELECT id FROM career_roles WHERE title = %s LIMIT 1",
        ("Machine Learning Engineer",),
        fetch_one=True,
    )
    target_role_id = default_role["id"] if default_role else None

    password_hash = generate_password_hash(password)

    write_result = execute_write(
        """
        INSERT INTO users (full_name, email, password_hash, degree, semester, cgpa, target_role_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (
            full_name,
            email,
            password_hash,
            degree[:120] if degree else None,
            semester[:40] if semester else None,
            0.00,
            target_role_id,
        ),
    )

    user = fetch_safe_user_by_id(write_result["lastrowid"])
    if not user:
        raise APIError("Failed to retrieve newly created user profile.", status_code=500, code="REGISTRATION_FAILED")

    token, expires_in = create_access_token(user)
    return {
        "user": user,
        "token": token,
        "token_type": "Bearer",
        "expires_in": expires_in,
    }


def login_user(data: dict) -> dict:
    """Authenticate user credentials against MySQL and issue a signed JWT."""
    if not isinstance(data, dict):
        raise APIError("Request body must be a valid JSON object.", status_code=400, code="INVALID_PAYLOAD")

    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not validate_email_format(email) or not password:
        raise APIError(
            "Valid email address and password are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    row = execute_query(
        "SELECT id, email, password_hash FROM users WHERE email = %s LIMIT 1",
        (email,),
        fetch_one=True,
    )

    stored_hash = row.get("password_hash") if row else None
    if not row or not stored_hash or not check_password_hash(stored_hash, password):
        raise APIError(
            "Invalid email address or password.",
            status_code=401,
            code="INVALID_CREDENTIALS",
        )

    user = fetch_safe_user_by_id(int(row["id"]))
    if not user:
        raise APIError("User account could not be loaded.", status_code=500, code="AUTH_ERROR")

    token, expires_in = create_access_token(user)
    return {
        "user": user,
        "token": token,
        "token_type": "Bearer",
        "expires_in": expires_in,
    }


def get_authenticated_user(user_id: int) -> dict:
    """Return non-sensitive profile data for an authenticated user."""
    user = fetch_safe_user_by_id(user_id)
    if not user:
        raise APIError("User not found.", status_code=404, code="USER_NOT_FOUND")
    return user


def logout_user(token_payload: dict) -> dict:
    """Revoke the current JWT token on the server."""
    if token_payload:
        revoke_token(token_payload.get("jti"), token_payload.get("exp"))
    return {"logged_out": True}
