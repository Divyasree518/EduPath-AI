"""Authentication API blueprint for registration, login, profile, and logout."""

from flask import Blueprint, g, request

from backend.services.auth_service import (
    get_authenticated_user,
    login_user,
    logout_user,
    register_user,
)
from backend.utils.auth_helpers import token_required
from backend.utils.rate_limiter import rate_limit
from backend.utils.responses import APIError, success_response

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _parse_json_body() -> dict:
    data = request.get_json(silent=True)
    if data is None:
        raise APIError("Invalid or missing JSON request body.", status_code=400, code="INVALID_JSON")
    return data


@auth_bp.post("/register")
@rate_limit(limit=10, window_seconds=60, key_prefix="auth_register")
def register():
    """Register a new student account in MySQL and issue a JWT."""
    payload = _parse_json_body()
    result = register_user(payload)
    return success_response(
        data=result,
        message="Account created successfully",
        status_code=201,
    )


@auth_bp.post("/login")
@rate_limit(limit=15, window_seconds=60, key_prefix="auth_login")
def login():
    """Authenticate an existing student account and issue a JWT."""
    payload = _parse_json_body()
    result = login_user(payload)
    return success_response(
        data=result,
        message="Login successful",
        status_code=200,
    )


@auth_bp.get("/me")
@token_required
def get_me():
    """Return the currently authenticated user's profile."""
    user = get_authenticated_user(g.current_user["id"])
    return success_response(
        data={"user": user},
        message="Authenticated user profile retrieved",
    )


@auth_bp.post("/logout")
@token_required
def logout():
    """Invalidate the caller's current JWT token."""
    result = logout_user(g.token_payload)
    return success_response(
        data=result,
        message="Logged out successfully",
    )
