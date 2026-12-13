"""Protected dashboard data API blueprint."""

from flask import Blueprint, g, request

from backend.services.dashboard_service import (
    get_dashboard_activity,
    get_dashboard_overview,
    get_dashboard_progress,
    update_dashboard_profile,
)
from backend.utils.auth_helpers import token_required
from backend.utils.responses import APIError, success_response

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


@dashboard_bp.get("/overview")
@token_required
def dashboard_overview():
    """Return authenticated student profile, summary metrics, and sections from MySQL."""
    data = get_dashboard_overview(g.current_user)
    return success_response(data=data, message="Dashboard overview retrieved")


@dashboard_bp.get("/profile")
@token_required
def dashboard_profile():
    """Return authenticated student's profile details from MySQL."""
    return success_response(data={"user": g.current_user}, message="Student profile retrieved")


@dashboard_bp.put("/profile")
@token_required
def dashboard_update_profile():
    """Update authenticated student's own profile in MySQL."""
    payload = request.get_json(silent=True)
    if payload is None:
        raise APIError("Invalid or missing JSON request body.", status_code=400, code="INVALID_JSON")
    updated_user = update_dashboard_profile(g.current_user["id"], payload)
    return success_response(data={"user": updated_user}, message="Student profile updated")


@dashboard_bp.get("/activity")
@token_required
def dashboard_activity():
    """Return latest authenticated student activities from MySQL."""
    activities = get_dashboard_activity(g.current_user["id"])
    return success_response(
        data={"activities": activities, "total": len(activities)},
        message="Dashboard activity retrieved",
    )


@dashboard_bp.get("/progress")
@token_required
def dashboard_progress():
    """Return real chart series and progress metrics from MySQL."""
    progress = get_dashboard_progress(g.current_user)
    return success_response(data=progress, message="Dashboard progress retrieved")
