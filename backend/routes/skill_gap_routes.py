"""Module 4: AI-Powered Skill Gap Analyzer routes."""

from flask import Blueprint, g, request

from backend.services.skill_gap_service import (
    add_manual_skill,
    analyze_skill_gap,
    collect_and_sync_student_skills,
    delete_manual_skill,
    get_analysis_detail,
    get_analysis_history,
    get_careers_with_skill_requirements,
    push_gaps_to_roadmap,
    update_manual_skill,
)
from backend.utils.auth_helpers import token_required
from backend.utils.rate_limiter import rate_limit
from backend.utils.responses import APIError, module_status, success_response

skill_gap_bp = Blueprint("skill_gap", __name__, url_prefix="/api/skill-gap")


@skill_gap_bp.get("/status")
def skill_gap_status():
    """Return Intelligent Skill Gap Analyzer module readiness."""
    return module_status(
        module_name="Intelligent Skill Gap Analyzer",
        summary="Multi-source skill extraction, role benchmarking, and MySQL gap persistence active.",
    )


@skill_gap_bp.get("/careers")
def list_careers_for_skill_gap():
    """Return career roles with categorized Essential, Important, and Optional skills."""
    careers = get_careers_with_skill_requirements()
    return success_response(
        data={"careers": careers, "total": len(careers)},
        message="Career skill requirements retrieved",
    )


@skill_gap_bp.get("/skills")
@token_required
def list_student_skills():
    """Retrieve and categorize the authenticated student's verified skills across sources."""
    profile = collect_and_sync_student_skills(g.current_user)
    return success_response(data=profile, message="Student skills retrieved")


@skill_gap_bp.post("/skills")
@token_required
def create_student_skill():
    """Add a manual skill to the authenticated student's profile."""
    payload = request.get_json(silent=True)
    if payload is None:
        raise APIError("Invalid or missing JSON request body.", status_code=400, code="INVALID_JSON")
    skill = add_manual_skill(g.current_user["id"], payload)
    return success_response(data={"skill": skill}, message="Skill added", status_code=201)


@skill_gap_bp.put("/skills/<int:skill_id>")
@token_required
def edit_student_skill(skill_id: int):
    """Update a student-owned skill."""
    payload = request.get_json(silent=True)
    if payload is None:
        raise APIError("Invalid or missing JSON request body.", status_code=400, code="INVALID_JSON")
    skill = update_manual_skill(g.current_user["id"], skill_id, payload)
    return success_response(data={"skill": skill}, message="Skill updated")


@skill_gap_bp.delete("/skills/<int:skill_id>")
@token_required
def remove_student_skill(skill_id: int):
    """Remove a student-owned skill."""
    result = delete_manual_skill(g.current_user["id"], skill_id)
    return success_response(data=result, message="Skill deleted")


@skill_gap_bp.post("/analyze")
@rate_limit(limit=20, window_seconds=60, key_prefix="skill_gap_analyze")
@token_required
def run_skill_gap_analysis():
    """Compare authenticated student's skills against selected career role and persist in MySQL."""
    payload = request.get_json(silent=True)
    if payload is None or not isinstance(payload, dict):
        raise APIError("Invalid or missing JSON request body.", status_code=400, code="INVALID_JSON")

    role_id = payload.get("role_id")
    if role_id in (None, ""):
        role_id = g.current_user.get("target_role_id")
    if role_id in (None, ""):
        raise APIError("role_id is required.", status_code=400, code="VALIDATION_ERROR")

    analysis = analyze_skill_gap(g.current_user, role_id)
    return success_response(
        data=analysis,
        message="Skill gap analysis completed and saved",
        status_code=201,
    )


@skill_gap_bp.get("/history")
@token_required
def list_skill_gap_history():
    """Return previous skill-gap analyses strictly for the authenticated student."""
    history = get_analysis_history(g.current_user["id"])
    return success_response(
        data={"analyses": history, "total": len(history)},
        message="Skill gap history retrieved",
    )


@skill_gap_bp.get("/<int:analysis_id>")
@token_required
def get_skill_gap_analysis(analysis_id: int):
    """Return a single skill-gap analysis owned by the authenticated student."""
    detail = get_analysis_detail(g.current_user["id"], analysis_id)
    return success_response(data=detail, message="Skill gap analysis retrieved")


@skill_gap_bp.post("/push-to-roadmap")
@token_required
def push_analysis_gaps_to_roadmap():
    """Push missing skill gaps from an analysis into the student's MySQL learning roadmap."""
    payload = request.get_json(silent=True)
    if payload is None or not isinstance(payload, dict) or not payload.get("analysis_id"):
        raise APIError("analysis_id is required.", status_code=400, code="VALIDATION_ERROR")
    try:
        aid = int(payload["analysis_id"])
    except (TypeError, ValueError) as exc:
        raise APIError("Invalid analysis_id.", status_code=400, code="VALIDATION_ERROR") from exc

    result = push_gaps_to_roadmap(g.current_user["id"], aid)
    return success_response(data=result, message="Learning roadmap updated from skill gaps")
