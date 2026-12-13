"""Module 6: AI Interview Preparation Assistant routes."""

from flask import Blueprint, g, request

from backend.services.interview_service import (
    complete_interview_session,
    get_interview_feedback,
    get_interview_history,
    get_interview_model_status,
    get_interview_modes,
    get_interview_session,
    start_interview_session,
    submit_interview_answer,
)
from backend.utils.auth_helpers import token_required
from backend.utils.rate_limiter import rate_limit
from backend.utils.responses import APIError, module_status, success_response

interview_bp = Blueprint("interview", __name__, url_prefix="/api/interview")


@interview_bp.get("/status")
def interview_status():
    """Return AI Interview Preparation Assistant module readiness."""
    return module_status(
        module_name="AI Interview Preparation Assistant",
        summary="Mock question generation (Technical, HR, Resume, Career) and Gemini/rubric evaluation active.",
    )


@interview_bp.get("/model-status")
def interview_model_status():
    """Return Interview engine readiness and Gemini configuration state."""
    return success_response(data=get_interview_model_status(), message="Interview engine status retrieved")


@interview_bp.get("/modes")
def interview_modes():
    """Return supported interview modes, technical/HR topics, difficulties, and careers."""
    return success_response(data=get_interview_modes(), message="Interview modes and topics retrieved")


@interview_bp.post("/start")
@rate_limit(limit=15, window_seconds=60, key_prefix="interview_start")
@token_required
def start_interview():
    """Create and persist a personalized interview practice session in MySQL."""
    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise APIError("Invalid JSON request body.", status_code=400, code="INVALID_JSON")

    session = start_interview_session(g.current_user, payload)
    return success_response(
        data=session,
        message="Interview session started",
        status_code=201,
    )


@interview_bp.get("/history")
@token_required
def interview_history():
    """Return all interview practice sessions owned by the authenticated student."""
    sessions = get_interview_history(g.current_user["id"])
    return success_response(
        data={"sessions": sessions, "total": len(sessions)},
        message="Interview history retrieved",
    )


@interview_bp.get("/<int:session_id>")
@token_required
def get_session(session_id: int):
    """Return a single interview session owned by the authenticated student."""
    session = get_interview_session(g.current_user["id"], session_id)
    return success_response(data=session, message="Interview session retrieved")


@interview_bp.post("/<int:session_id>/answer")
@rate_limit(limit=30, window_seconds=60, key_prefix="interview_answer")
@token_required
def submit_answer(session_id: int):
    """Submit and evaluate an answer for a question inside an owned session."""
    payload = request.get_json(silent=True)
    if payload is None or not isinstance(payload, dict):
        raise APIError("Invalid or missing JSON request body.", status_code=400, code="INVALID_JSON")

    result = submit_interview_answer(g.current_user["id"], session_id, payload)
    return success_response(data=result, message="Answer evaluated and saved")


@interview_bp.post("/<int:session_id>/complete")
@token_required
def complete_session(session_id: int):
    """Finalize an owned interview session and compute overall feedback & topic breakdown."""
    result = complete_interview_session(g.current_user["id"], session_id)
    return success_response(data=result, message="Interview session completed")


@interview_bp.get("/<int:session_id>/feedback")
@token_required
def session_feedback(session_id: int):
    """Return final feedback breakdown for a completed user-owned interview session."""
    result = get_interview_feedback(g.current_user["id"], session_id)
    return success_response(data=result, message="Interview feedback retrieved")
