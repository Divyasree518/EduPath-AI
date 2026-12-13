"""Module 1: AI Resume Analyzer routes."""

from flask import Blueprint, g, request

from backend.services.resume_service import (
    analyze_resume,
    delete_resume,
    get_resume_detail,
    get_resume_history,
    upload_resume,
)
from backend.utils.auth_helpers import token_required
from backend.utils.file_parser import FileValidationError
from backend.utils.rate_limiter import rate_limit
from backend.utils.responses import APIError, error_response, module_status, success_response

resume_bp = Blueprint("resume", __name__, url_prefix="/api/resume")


@resume_bp.get("/status")
def resume_status():
    """Return AI Resume Analyzer module readiness."""
    return module_status(
        module_name="AI Resume Analyzer",
        summary="PDF/DOCX upload, spaCy NLP extraction, scoring, and Gemini feedback active.",
    )


@resume_bp.post("/upload")
@rate_limit(limit=20, window_seconds=60, key_prefix="resume_upload")
@token_required
def upload_resume_endpoint():
    """Upload, validate, and extract text from a PDF or DOCX resume."""
    file_storage = request.files.get("file")
    target_role_id = request.form.get("target_role_id")
    target_role = request.form.get("target_role")

    try:
        result = upload_resume(
            file_storage=file_storage,
            user_id=g.current_user["id"],
            target_role_id=target_role_id,
            target_role_title=target_role,
        )
    except FileValidationError as exc:
        return error_response(message=exc.message, status_code=exc.status_code, code=exc.code)

    return success_response(data=result, message="Resume uploaded and parsed successfully", status_code=201)


@resume_bp.post("/analyze")
@rate_limit(limit=20, window_seconds=60, key_prefix="resume_analyze")
@token_required
def analyze_resume_endpoint():
    """Analyze an uploaded resume (by resume_id or multipart file) and persist results in MySQL."""
    user_id = g.current_user["id"]

    if request.content_type and "multipart/form-data" in request.content_type.lower():
        file_storage = request.files.get("file")
        resume_id = request.form.get("resume_id")
        target_role_id = request.form.get("target_role_id")
        target_role = request.form.get("target_role")
    else:
        payload = request.get_json(silent=True)
        if payload is None:
            raise APIError("Invalid or missing request payload.", status_code=400, code="INVALID_PAYLOAD")
        file_storage = None
        resume_id = payload.get("resume_id")
        target_role_id = payload.get("target_role_id")
        target_role = payload.get("target_role")

    try:
        result = analyze_resume(
            user_id=user_id,
            resume_id=resume_id,
            file_storage=file_storage,
            target_role_id=target_role_id,
            target_role_title=target_role,
        )
    except FileValidationError as exc:
        return error_response(message=exc.message, status_code=exc.status_code, code=exc.code)

    return success_response(data=result, message="Resume analysis completed and saved", status_code=200)


@resume_bp.get("/history")
@token_required
def resume_history_endpoint():
    """Return all resume analyses belonging strictly to the authenticated user."""
    history = get_resume_history(g.current_user["id"])
    return success_response(
        data={"resumes": history, "total": len(history)},
        message="Resume history retrieved",
    )


@resume_bp.get("/<int:resume_id>")
@token_required
def get_resume_endpoint(resume_id: int):
    """Return full analysis details for a single user-owned resume."""
    detail = get_resume_detail(g.current_user["id"], resume_id)
    return success_response(data=detail, message="Resume analysis retrieved")


@resume_bp.delete("/<int:resume_id>")
@token_required
def delete_resume_endpoint(resume_id: int):
    """Delete a user-owned resume record and its securely stored file."""
    result = delete_resume(g.current_user["id"], resume_id)
    return success_response(data=result, message="Resume deleted successfully")
