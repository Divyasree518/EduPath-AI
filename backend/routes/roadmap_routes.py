"""Module 5: Personalized AI Learning Roadmap Generator routes."""

from flask import Blueprint, g, request

from backend.services.roadmap_service import (
    add_or_update_milestone,
    generate_personalized_roadmap,
    get_current_roadmap,
    get_roadmap_detail,
    get_roadmap_history,
    get_roadmap_model_status,
    get_roadmap_progress,
    update_task_status,
)
from backend.utils.auth_helpers import token_required
from backend.utils.rate_limiter import rate_limit
from backend.utils.responses import APIError, module_status, success_response

roadmap_bp = Blueprint("roadmap", __name__, url_prefix="/api/roadmap")


@roadmap_bp.get("/status")
def roadmap_status():
    """Return Personalized Learning Roadmap module readiness."""
    return module_status(
        module_name="Personalized Learning Roadmap",
        summary="AI 4-level roadmap generator, weekly study scheduler, and progress tracking active.",
    )


@roadmap_bp.get("/model-status")
def roadmap_model_status():
    """Return roadmap generator readiness, Gemini availability, and supported careers."""
    status = get_roadmap_model_status()
    return success_response(data=status, message="Roadmap engine status retrieved")


@roadmap_bp.post("/generate")
@rate_limit(limit=15, window_seconds=60, key_prefix="roadmap_generate")
@token_required
def generate_roadmap():
    """Generate and persist a personalized 4-level roadmap and study schedule in MySQL."""
    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise APIError("Invalid JSON request body.", status_code=400, code="INVALID_JSON")

    roadmap = generate_personalized_roadmap(g.current_user, payload)
    return success_response(
        data=roadmap,
        message="Personalized learning roadmap generated and saved",
        status_code=201,
    )


@roadmap_bp.get("/current")
@token_required
def current_roadmap():
    """Return the latest active roadmap for the authenticated student."""
    result = get_current_roadmap(g.current_user["id"])
    return success_response(data=result, message="Current roadmap retrieved")


@roadmap_bp.get("/history")
@token_required
def roadmap_history():
    """Return all roadmaps created by the authenticated student."""
    history = get_roadmap_history(g.current_user["id"])
    return success_response(
        data={"roadmaps": history, "total": len(history)},
        message="Roadmap history retrieved",
    )


@roadmap_bp.get("/<int:roadmap_id>")
@token_required
def get_roadmap(roadmap_id: int):
    """Return a single roadmap owned by the authenticated student."""
    detail = get_roadmap_detail(g.current_user["id"], roadmap_id)
    return success_response(data=detail, message="Roadmap retrieved")


@roadmap_bp.put("/<int:roadmap_id>/tasks/<int:task_id>")
@token_required
def update_roadmap_task(roadmap_id: int, task_id: int):
    """Update task completion status on a user-owned roadmap."""
    payload = request.get_json(silent=True)
    if payload is None or not isinstance(payload, dict):
        raise APIError("Invalid or missing JSON request body.", status_code=400, code="INVALID_JSON")

    detail = update_task_status(
        user_id=g.current_user["id"],
        roadmap_id=roadmap_id,
        task_id=task_id,
        status=payload.get("status"),
    )
    return success_response(data=detail, message="Task status updated")


@roadmap_bp.get("/<int:roadmap_id>/progress")
@token_required
def roadmap_progress(roadmap_id: int):
    """Return real completion metrics and milestones for a user-owned roadmap."""
    data = get_roadmap_progress(g.current_user["id"], roadmap_id)
    return success_response(data=data, message="Roadmap progress retrieved")


@roadmap_bp.post("/<int:roadmap_id>/milestones")
@token_required
def manage_roadmap_milestone(roadmap_id: int):
    """Create a custom milestone or update milestone achievement on a user-owned roadmap."""
    payload = request.get_json(silent=True)
    if payload is None or not isinstance(payload, dict):
        raise APIError("Invalid or missing JSON request body.", status_code=400, code="INVALID_JSON")

    detail = add_or_update_milestone(g.current_user["id"], roadmap_id, payload)
    return success_response(data=detail, message="Roadmap milestone updated", status_code=201)
