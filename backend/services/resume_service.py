"""Business logic for uploading, analyzing, storing, and managing user resumes in MySQL."""

import json
from typing import Any

from backend.services.gemini_service import generate_resume_ai_feedback
from backend.services.resume_nlp import extract_resume_entities
from backend.services.resume_scorer import evaluate_resume_score
from backend.utils.auth_helpers import _parse_json_field
from backend.utils.file_parser import delete_stored_file, validate_and_extract_upload
from backend.utils.responses import APIError
from database.db import execute_query, execute_write

DEFAULT_ROLE_SKILLS: dict[str, list[str]] = {
    "Machine Learning Engineer": ["Python", "Scikit-learn", "Deep Learning", "TensorFlow", "PyTorch", "SQL", "MLOps", "Docker", "spaCy"],
    "Data Scientist": ["Python", "Pandas", "NumPy", "SQL", "Scikit-learn", "Statistics", "Matplotlib", "A/B Testing"],
    "Full Stack AI Developer": ["Python", "Flask", "JavaScript", "HTML", "CSS", "SQL", "REST APIs", "System Design", "Gemini API", "Git"],
    "MLOps Engineer": ["Python", "Docker", "Kubernetes", "CI/CD", "MLOps", "MLflow", "Linux", "AWS", "System Design"],
    "Backend Systems Engineer": ["Python", "Flask", "SQL", "MySQL", "REST APIs", "Docker", "Git", "Data Structures", "System Design"],
}


def _iso(val: Any) -> str | None:
    return val.isoformat() if hasattr(val, "isoformat") else (str(val) if val is not None else None)


def _resolve_target_role(target_role_id: int | str | None = None, target_role_title: str | None = None) -> dict[str, Any]:
    """Resolve target career role and required skills from MySQL (with curated fallback list)."""
    role_row = None
    if target_role_id not in (None, ""):
        try:
            rid = int(target_role_id)
        except (TypeError, ValueError) as exc:
            raise APIError("Invalid target_role_id.", status_code=400, code="INVALID_ROLE") from exc
        role_row = execute_query(
            "SELECT id, title, description FROM career_roles WHERE id = %s LIMIT 1",
            (rid,),
            fetch_one=True,
        )
        if not role_row:
            raise APIError("Target career role not found.", status_code=404, code="ROLE_NOT_FOUND")
    elif target_role_title:
        role_row = execute_query(
            "SELECT id, title, description FROM career_roles WHERE LOWER(title) = LOWER(%s) LIMIT 1",
            (target_role_title.strip(),),
            fetch_one=True,
        )

    if role_row:
        skill_rows = execute_query(
            "SELECT skill_name FROM role_skills WHERE role_id = %s ORDER BY required_level DESC, skill_name ASC",
            (role_row["id"],),
        )
        skills = [r["skill_name"] for r in skill_rows] or DEFAULT_ROLE_SKILLS.get(role_row["title"], [])
        ref_text = f"{role_row['title']} {role_row.get('description', '')} {' '.join(skills)}"
        return {
            "role_id": int(role_row["id"]),
            "role_title": role_row["title"],
            "skills": skills,
            "reference_text": ref_text,
        }

    chosen_title = (target_role_title or "Machine Learning Engineer").strip()
    skills = DEFAULT_ROLE_SKILLS.get(chosen_title, DEFAULT_ROLE_SKILLS["Machine Learning Engineer"])
    return {
        "role_id": None,
        "role_title": chosen_title,
        "skills": skills,
        "reference_text": f"{chosen_title} {' '.join(skills)}",
    }


def upload_resume(file_storage, user_id: int, target_role_id=None, target_role_title=None) -> dict[str, Any]:
    """Validate, securely store, extract text, and create a MySQL resume record."""
    parsed = validate_and_extract_upload(file_storage, user_id)
    role_info = _resolve_target_role(target_role_id, target_role_title)

    write_res = execute_write(
        """
        INSERT INTO resumes (
            user_id, target_role_id, file_name, stored_filename, file_size, mime_type, extracted_text, ats_score
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            role_info["role_id"],
            parsed["original_filename"],
            parsed["stored_filename"],
            parsed["file_size"],
            parsed["mime_type"],
            parsed["extracted_text"],
            0.00,
        ),
    )

    resume_id = write_res["lastrowid"]
    row = execute_query(
        "SELECT id, file_name, file_size, mime_type, created_at FROM resumes WHERE id = %s AND user_id = %s LIMIT 1",
        (resume_id, user_id),
        fetch_one=True,
    )

    return {
        "resume_id": int(resume_id),
        "file_name": parsed["original_filename"],
        "file_size": parsed["file_size"],
        "mime_type": parsed["mime_type"],
        "target_role": role_info["role_title"],
        "word_count": len(parsed["extracted_text"].split()),
        "extracted_preview": parsed["extracted_text"][:500],
        "created_at": _iso((row or {}).get("created_at")),
    }


def analyze_resume(
    user_id: int,
    resume_id: int | None = None,
    file_storage=None,
    target_role_id=None,
    target_role_title: str | None = None,
) -> dict[str, Any]:
    """Run NLP extraction, deterministic scoring, and Gemini/rule feedback, then persist in MySQL."""
    if file_storage is not None:
        uploaded = upload_resume(file_storage, user_id, target_role_id, target_role_title)
        resume_id = uploaded["resume_id"]

    if resume_id is None:
        raise APIError("Provide a valid resume_id or upload a PDF/DOCX resume file.", status_code=400, code="MISSING_RESUME")

    try:
        rid = int(resume_id)
    except (TypeError, ValueError) as exc:
        raise APIError("Invalid resume_id.", status_code=400, code="INVALID_RESUME_ID") from exc

    resume_row = execute_query(
        """
        SELECT id, user_id, target_role_id, file_name, extracted_text, created_at
        FROM resumes
        WHERE id = %s AND user_id = %s
        LIMIT 1
        """,
        (rid, user_id),
        fetch_one=True,
    )
    if not resume_row:
        raise APIError("Resume record not found.", status_code=404, code="RESUME_NOT_FOUND")

    raw_text = (resume_row.get("extracted_text") or "").strip()
    if len(raw_text) < 20:
        raise APIError("Resume contains insufficient readable text for analysis.", status_code=422, code="UNREADABLE_DOCUMENT")

    effective_role_id = target_role_id if target_role_id not in (None, "") else resume_row.get("target_role_id")
    role_info = _resolve_target_role(effective_role_id, target_role_title)

    extracted = extract_resume_entities(raw_text, role_info["reference_text"])
    scoring = evaluate_resume_score(raw_text, extracted, role_info["role_title"], role_info["skills"])
    ai_feedback = generate_resume_ai_feedback(raw_text, extracted, scoring, role_info["role_title"])

    feedback_summary = (
        ai_feedback["personalized_suggestions"][0]
        if ai_feedback.get("personalized_suggestions")
        else f"Resume scored {scoring['overall_score']}/100 for {role_info['role_title']}."
    )

    analysis_payload = {
        "target_role": role_info["role_title"],
        "extracted": extracted,
        "scoring": scoring,
        "ai_feedback": ai_feedback,
    }

    execute_write(
        """
        UPDATE resumes
        SET target_role_id = %s,
            detected_skills = %s,
            missing_skills = %s,
            ats_score = %s,
            feedback_summary = %s,
            analysis_result = %s
        WHERE id = %s AND user_id = %s
        """,
        (
            role_info["role_id"],
            json.dumps(extracted.get("technical_skills", [])),
            json.dumps(scoring.get("missing_target_skills", [])),
            scoring["overall_score"],
            feedback_summary[:1000],
            json.dumps(analysis_payload),
            rid,
            user_id,
        ),
    )

    return _format_resume_detail(
        {
            "id": rid,
            "file_name": resume_row["file_name"],
            "ats_score": scoring["overall_score"],
            "detected_skills": extracted.get("technical_skills", []),
            "missing_skills": scoring.get("missing_target_skills", []),
            "feedback_summary": feedback_summary,
            "analysis_result": analysis_payload,
            "target_role": role_info["role_title"],
            "created_at": resume_row.get("created_at"),
        }
    )


def get_resume_history(user_id: int) -> list[dict[str, Any]]:
    """Return all uploaded/analyzed resumes strictly belonging to the authenticated user."""
    rows = execute_query(
        """
        SELECT
            r.id,
            r.file_name,
            r.file_size,
            r.mime_type,
            r.ats_score,
            r.detected_skills,
            r.missing_skills,
            r.feedback_summary,
            r.created_at,
            cr.title AS target_role
        FROM resumes r
        LEFT JOIN career_roles cr ON r.target_role_id = cr.id
        WHERE r.user_id = %s
        ORDER BY r.created_at DESC, r.id DESC
        """,
        (user_id,),
    )
    items = []
    for r in rows:
        detected = _parse_json_field(r.get("detected_skills"), [])
        missing = _parse_json_field(r.get("missing_skills"), [])
        ats = float(r["ats_score"]) if r.get("ats_score") is not None else 0.0
        items.append(
            {
                "id": int(r["id"]),
                "file_name": r["file_name"],
                "file_size": int(r["file_size"]) if r.get("file_size") is not None else None,
                "mime_type": r.get("mime_type"),
                "target_role": r.get("target_role"),
                "ats_score": ats if ats > 0 else None,
                "detected_skills": detected if isinstance(detected, list) else [],
                "missing_skills": missing if isinstance(missing, list) else [],
                "feedback_summary": r.get("feedback_summary") or "",
                "created_at": _iso(r.get("created_at")),
            }
        )
    return items


def get_resume_detail(user_id: int, resume_id: int) -> dict[str, Any]:
    """Return a single resume and its complete analysis strictly for the owning user."""
    row = execute_query(
        """
        SELECT
            r.id,
            r.file_name,
            r.file_size,
            r.mime_type,
            r.ats_score,
            r.detected_skills,
            r.missing_skills,
            r.feedback_summary,
            r.analysis_result,
            r.created_at,
            cr.title AS target_role
        FROM resumes r
        LEFT JOIN career_roles cr ON r.target_role_id = cr.id
        WHERE r.id = %s AND r.user_id = %s
        LIMIT 1
        """,
        (resume_id, user_id),
        fetch_one=True,
    )
    if not row:
        raise APIError("Resume not found.", status_code=404, code="RESUME_NOT_FOUND")
    return _format_resume_detail(row)


def delete_resume(user_id: int, resume_id: int) -> dict[str, Any]:
    """Delete a resume record and its securely stored file strictly for the owning user."""
    row = execute_query(
        "SELECT id, stored_filename FROM resumes WHERE id = %s AND user_id = %s LIMIT 1",
        (resume_id, user_id),
        fetch_one=True,
    )
    if not row:
        raise APIError("Resume not found.", status_code=404, code="RESUME_NOT_FOUND")

    delete_stored_file(row.get("stored_filename"))
    execute_write("DELETE FROM resumes WHERE id = %s AND user_id = %s", (resume_id, user_id))
    return {"deleted": True, "resume_id": int(resume_id)}


def _format_resume_detail(row: dict[str, Any]) -> dict[str, Any]:
    detected = _parse_json_field(row.get("detected_skills"), [])
    missing = _parse_json_field(row.get("missing_skills"), [])
    analysis = _parse_json_field(row.get("analysis_result"), None)
    ats = float(row["ats_score"]) if row.get("ats_score") is not None else 0.0

    return {
        "id": int(row["id"]),
        "file_name": row["file_name"],
        "file_size": int(row["file_size"]) if row.get("file_size") is not None else None,
        "mime_type": row.get("mime_type"),
        "target_role": row.get("target_role") or (analysis.get("target_role") if isinstance(analysis, dict) else None),
        "ats_score": ats if ats > 0 else None,
        "detected_skills": detected if isinstance(detected, list) else [],
        "missing_skills": missing if isinstance(missing, list) else [],
        "feedback_summary": row.get("feedback_summary") or "",
        "analysis": analysis,
        "created_at": _iso(row.get("created_at")),
    }
