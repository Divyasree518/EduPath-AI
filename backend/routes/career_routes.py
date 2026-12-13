"""Module 2: ML-Based Career Recommendation Engine routes."""

from flask import Blueprint, g, request

from backend.services.career_service import (
    generate_and_save_recommendations,
    get_all_roles,
    get_model_status,
    get_role_by_id,
    get_user_recommendations,
)
from backend.utils.auth_helpers import token_required
from backend.utils.responses import APIError, module_status, success_response

career_bp = Blueprint("career", __name__, url_prefix="/api/career")


@career_bp.get("/status")
def career_status():
    """Return Career Recommendation Engine module readiness."""
    return module_status(
        module_name="Career Recommendation Engine",
        summary="Scikit-learn career recommendation model and MySQL catalog endpoints active.",
    )


@career_bp.get("/model-status")
def career_model_status():
    """Return ML model availability, algorithm, and evaluated performance metrics."""
    status = get_model_status()
    return success_response(data=status, message="Career model status retrieved")


@career_bp.get("/roles")
def list_career_roles():
    """Return all career roles and required skills from MySQL."""
    roles = get_all_roles()
    return success_response(
        data={"roles": roles, "total": len(roles)},
        message="Career roles retrieved",
    )


@career_bp.get("/roles/<int:role_id>")
def get_career_role_detail(role_id: int):
    """Return full details and required skills for a single career role."""
    role = get_role_by_id(role_id)
    return success_response(data={"role": role}, message="Career role retrieved")


@career_bp.get("/recommendations")
@token_required
def fetch_career_recommendations():
    """Return saved or freshly predicted Top 5 career recommendations for the authenticated student."""
    result = get_user_recommendations(g.current_user)
    return success_response(data=result, message="Career recommendations retrieved")


@career_bp.post("/recommendations")
@token_required
def refresh_career_recommendations():
    """Generate and persist Top 5 ML career recommendations for the authenticated student."""
    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise APIError("Request body must be a JSON object.", status_code=400, code="INVALID_PAYLOAD")

    career_interests = payload.get("career_interests")
    additional_skills = payload.get("additional_skills")

    if career_interests is not None and not isinstance(career_interests, list):
        raise APIError("career_interests must be a list of strings.", status_code=400, code="VALIDATION_ERROR")
    if additional_skills is not None and not isinstance(additional_skills, list):
        raise APIError("additional_skills must be a list of strings.", status_code=400, code="VALIDATION_ERROR")

    result = generate_and_save_recommendations(
        user=g.current_user,
        career_interests=career_interests,
        additional_skills=additional_skills,
    )
    return success_response(data=result, message="Career recommendations generated")
