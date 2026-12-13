"""ML-backed Career Recommendation Engine service integrated with MySQL."""

import json
import re
from typing import Any

from backend.utils.auth_helpers import _parse_json_field
from backend.utils.responses import APIError
from database.db import execute_query, execute_write
from ml.data.career_catalog import CATALOG_BY_TITLE
from ml.inference.career_predictor import get_career_model_status, predict_career_probabilities

SCORE_DISCLAIMER = (
    "ML confidence reflects classifier probability across the 10 trained career categories, "
    "while skill match % measures overlap with required role skills. Neither guarantees job placement."
)


def _iso(val: Any) -> str | None:
    return val.isoformat() if hasattr(val, "isoformat") else (str(val) if val is not None else None)


def _infer_education_level(degree: str, resume_education: list[str]) -> int:
    combined = f"{degree} {' '.join(resume_education)}".lower()
    if re.search(r"\b(ph\.?d|m\.?tech|m\.?sc|m\.?e\.?|master|mca|mba)\b", combined):
        return 3
    if re.search(r"\b(b\.?tech|b\.?e\.?|b\.?sc|bca|bachelor)\b", combined):
        return 2
    if re.search(r"\b(diploma|bootcamp|associate)\b", combined):
        return 1
    return 0


def _collect_student_profile(
    user: dict[str, Any],
    career_interests: list[str] | None = None,
    additional_skills: list[str] | None = None,
) -> dict[str, Any]:
    """Assemble real student features strictly from MySQL user & resume records (never inventing missing info)."""
    user_id = int(user["id"])

    latest_resume = execute_query(
        """
        SELECT id, file_name, detected_skills, analysis_result, created_at
        FROM resumes
        WHERE user_id = %s
        ORDER BY created_at DESC, id DESC
        LIMIT 1
        """,
        (user_id,),
        fetch_one=True,
    )

    user_skills = [str(s).strip() for s in (user.get("skills") or []) if str(s).strip()]
    extra_skills = [str(s).strip() for s in (additional_skills or []) if str(s).strip()]
    interests = [str(i).strip() for i in (career_interests or []) if str(i).strip()]

    prog_langs: list[str] = []
    frameworks: list[str] = []
    databases: list[str] = []
    resume_skills: list[str] = []
    education_entries: list[str] = []
    projects: list[str] = []
    certifications: list[str] = []
    work_experience: list[str] = []

    if latest_resume:
        raw_det = _parse_json_field(latest_resume.get("detected_skills"), [])
        if isinstance(raw_det, list):
            resume_skills = [str(s).strip() for s in raw_det if str(s).strip()]

        analysis = _parse_json_field(latest_resume.get("analysis_result"), {})
        if isinstance(analysis, dict):
            extracted = analysis.get("extracted", {})
            if isinstance(extracted, dict):
                prog_langs = list(extracted.get("programming_languages") or [])
                frameworks = list(extracted.get("frameworks") or [])
                databases = list(extracted.get("databases") or [])
                education_entries = list(extracted.get("education") or [])
                projects = list(extracted.get("projects") or [])
                certifications = list(extracted.get("certifications") or [])
                work_experience = list(extracted.get("work_experience") or [])
                if not resume_skills:
                    resume_skills = list(extracted.get("technical_skills") or [])

    # Merge unique skills preserving case of first occurrence
    seen_lower: set[str] = set()
    technical_skills: list[str] = []
    for skill in [*user_skills, *resume_skills, *extra_skills]:
        low = skill.lower()
        if low and low not in seen_lower:
            seen_lower.add(low)
            technical_skills.append(skill)

    degree = (user.get("degree") or "").strip()
    if degree and degree not in education_entries:
        education_entries = [degree, *education_entries]

    edu_level = _infer_education_level(degree, education_entries)
    experience_years = min(3, len(work_experience))
    project_count = len(projects)
    cert_count = len(certifications)

    has_any_signal = bool(technical_skills or interests or projects or work_experience or certifications)

    edu_tokens = {1: "diploma", 2: "bachelor computer science", 3: "master computer science"}.get(edu_level, "")
    skills_text = " ".join([*technical_skills, *interests, edu_tokens]).strip()

    return {
        "user_id": user_id,
        "full_name": user.get("full_name"),
        "degree": degree,
        "semester": user.get("semester") or "",
        "cgpa": float(user.get("cgpa") or 0.0),
        "technical_skills": technical_skills,
        "programming_languages": prog_langs,
        "frameworks": frameworks,
        "databases": databases,
        "education": education_entries,
        "projects_count": project_count,
        "certifications_count": cert_count,
        "experience_count": len(work_experience),
        "career_interests": interests,
        "has_resume": bool(latest_resume),
        "latest_resume_name": latest_resume.get("file_name") if latest_resume else None,
        "profile_empty": not has_any_signal,
        "model_features": {
            "skills_text": skills_text,
            "skill_count": len(technical_skills),
            "education_level": edu_level,
            "experience_years": experience_years,
            "project_count": project_count,
            "cert_count": cert_count,
        },
    }


def _fetch_mysql_roles_with_skills() -> list[dict[str, Any]]:
    role_rows = execute_query(
        """
        SELECT
            id, title, category, description,
            preferred_skills, education_requirement, experience_requirement,
            avg_salary_range, demand_trend
        FROM career_roles
        ORDER BY id ASC
        """
    )
    skill_rows = execute_query(
        """
        SELECT role_id, skill_name, required_level, importance
        FROM role_skills
        ORDER BY required_level DESC, skill_name ASC
        """
    )
    skills_by_role: dict[int, list[dict[str, Any]]] = {}
    for row in skill_rows:
        skills_by_role.setdefault(int(row["role_id"]), []).append(
            {
                "skill_name": row["skill_name"],
                "required_level": int(row["required_level"]),
                "importance": row["importance"],
            }
        )

    roles = []
    for r in role_rows:
        rid = int(r["id"])
        catalog_meta = CATALOG_BY_TITLE.get(r["title"], {})
        pref = _parse_json_field(r.get("preferred_skills"), None)
        if not isinstance(pref, list):
            pref = catalog_meta.get("preferred_skills", [])
        roles.append(
            {
                "id": rid,
                "title": r["title"],
                "category": r["category"],
                "description": r["description"],
                "required_skills": skills_by_role.get(rid, []),
                "preferred_skills": pref,
                "education_requirement": r.get("education_requirement") or catalog_meta.get("education_requirement", ""),
                "experience_requirement": r.get("experience_requirement") or catalog_meta.get("experience_requirement", ""),
                "avg_salary_range": r.get("avg_salary_range") or catalog_meta.get("avg_salary_range", ""),
                "demand_trend": r.get("demand_trend") or catalog_meta.get("demand_trend", ""),
            }
        )
    return roles


def get_all_roles() -> list[dict[str, Any]]:
    """Return all career roles and required skills from MySQL."""
    return _fetch_mysql_roles_with_skills()


def get_role_by_id(role_id: int) -> dict[str, Any]:
    """Return a single career role with required & preferred skills from MySQL."""
    roles = _fetch_mysql_roles_with_skills()
    for role in roles:
        if role["id"] == int(role_id):
            return role
    raise APIError("Career role not found.", status_code=404, code="ROLE_NOT_FOUND")


def get_model_status() -> dict[str, Any]:
    """Return ML model artifact status and evaluation metrics."""
    return get_career_model_status()


def _build_explanation(
    role: dict[str, Any],
    matching_skills: list[str],
    missing_skills: list[str],
    ml_confidence_pct: float,
    skill_match_pct: float,
    profile: dict[str, Any],
) -> str:
    parts = []
    if matching_skills:
        parts.append(f"Matched {len(matching_skills)} role skill(s): {', '.join(matching_skills[:5])}.")
    else:
        parts.append(f"No direct required-skill overlap detected yet for {role['title']}.")

    if missing_skills:
        parts.append(f"Priority skills to build: {', '.join(missing_skills[:4])}.")
    else:
        parts.append("All core required skills for this role are present in your profile.")

    if profile.get("projects_count", 0) > 0:
        parts.append(f"Supported by {profile['projects_count']} resume project(s).")

    parts.append(
        f"ML classifier assigned {ml_confidence_pct:.1f}% probability with {skill_match_pct:.1f}% required-skill coverage."
    )
    return " ".join(parts)


def _compute_top_5_recommendations(profile: dict[str, Any]) -> list[dict[str, Any]]:
    roles = _fetch_mysql_roles_with_skills()
    if not roles:
        raise APIError("Career roles catalog is empty in MySQL.", status_code=500, code="CATALOG_EMPTY")

    ml_probs = predict_career_probabilities(profile["model_features"])
    student_skills_lower = {s.lower(): s for s in profile["technical_skills"]}

    scored_roles = []
    for role in roles:
        req_skill_objs = role["required_skills"]
        req_names = [s["skill_name"] for s in req_skill_objs]
        pref_names = [str(p) for p in role.get("preferred_skills", [])]

        matching_req = [name for name in req_names if name.lower() in student_skills_lower]
        missing_req = [name for name in req_names if name.lower() not in student_skills_lower]
        matching_pref = [name for name in pref_names if name.lower() in student_skills_lower]

        matching_skills = list(dict.fromkeys([*matching_req, *matching_pref]))
        skill_match_pct = round((len(matching_req) / len(req_names)) * 100.0, 1) if req_names else 0.0
        ml_confidence_pct = round(float(ml_probs.get(role["title"], 0.0)), 1)

        suitability_score = round(min(99.0, max(0.0, ml_confidence_pct * 0.45 + skill_match_pct * 0.55)), 1)

        skills_to_improve = missing_req[:4]
        if len(skills_to_improve) < 3:
            missing_pref = [p for p in pref_names if p.lower() not in student_skills_lower]
            skills_to_improve = list(dict.fromkeys([*skills_to_improve, *missing_pref]))[:4]

        explanation = _build_explanation(
            role=role,
            matching_skills=matching_skills,
            missing_skills=missing_req,
            ml_confidence_pct=ml_confidence_pct,
            skill_match_pct=skill_match_pct,
            profile=profile,
        )

        scored_roles.append(
            {
                "role_id": role["id"],
                "role_title": role["title"],
                "category": role["category"],
                "description": role["description"],
                "avg_salary_range": role["avg_salary_range"],
                "demand_trend": role["demand_trend"],
                "education_requirement": role["education_requirement"],
                "experience_requirement": role["experience_requirement"],
                "suitability_score": suitability_score,
                "ml_confidence_pct": ml_confidence_pct,
                "skill_match_pct": skill_match_pct,
                "matching_skills": matching_skills,
                "missing_skills": missing_req,
                "skills_to_improve": skills_to_improve,
                "required_skills": req_names,
                "career_explanation": explanation,
            }
        )

    scored_roles.sort(key=lambda r: (r["suitability_score"], r["ml_confidence_pct"], r["skill_match_pct"]), reverse=True)
    return scored_roles[:5]


def generate_and_save_recommendations(
    user: dict[str, Any],
    career_interests: list[str] | None = None,
    additional_skills: list[str] | None = None,
) -> dict[str, Any]:
    """Run ML career prediction on authenticated user's profile and save Top 5 to MySQL."""
    profile = _collect_student_profile(user, career_interests=career_interests, additional_skills=additional_skills)

    if profile["profile_empty"]:
        return {
            "profile": {k: v for k, v in profile.items() if k != "model_features"},
            "profile_empty": True,
            "persisted": False,
            "recommendations": [],
            "score_disclaimer": SCORE_DISCLAIMER,
            "message": "Your profile has no recorded skills, resume analysis, or career interests yet. Add skills in My Profile or upload a resume to generate personalized ML recommendations.",
        }

    top5 = _compute_top_5_recommendations(profile)
    user_id = int(user["id"])

    # Replace only previous career_fit recommendations for this user (keep performance predictions intact)
    execute_write(
        "DELETE FROM predictions WHERE user_id = %s AND prediction_type = 'career_fit'",
        (user_id,),
    )

    for rank, rec in enumerate(top5, start=1):
        details = {
            "rank": rank,
            "role_id": rec["role_id"],
            "role_title": rec["role_title"],
            "category": rec["category"],
            "description": rec["description"],
            "avg_salary_range": rec["avg_salary_range"],
            "demand_trend": rec["demand_trend"],
            "education_requirement": rec["education_requirement"],
            "experience_requirement": rec["experience_requirement"],
            "suitability_score": rec["suitability_score"],
            "ml_confidence_pct": rec["ml_confidence_pct"],
            "skill_match_pct": rec["skill_match_pct"],
            "matching_skills": rec["matching_skills"],
            "missing_skills": rec["missing_skills"],
            "skills_to_improve": rec["skills_to_improve"],
            "required_skills": rec["required_skills"],
            "summary": rec["career_explanation"],
            "career_interests": profile["career_interests"],
        }
        execute_write(
            """
            INSERT INTO predictions (
                user_id, prediction_type, current_cgpa, placement_probability, risk_level, details
            )
            VALUES (%s, 'career_fit', %s, %s, 'low', %s)
            """,
            (user_id, profile["cgpa"], rec["suitability_score"], json.dumps(details)),
        )

    return {
        "profile": {k: v for k, v in profile.items() if k != "model_features"},
        "profile_empty": False,
        "persisted": True,
        "recommendations": top5,
        "score_disclaimer": SCORE_DISCLAIMER,
    }


def get_user_recommendations(user: dict[str, Any]) -> dict[str, Any]:
    """Retrieve saved Top 5 career recommendations from MySQL or compute from current profile."""
    profile = _collect_student_profile(user)
    user_id = int(user["id"])

    saved_rows = execute_query(
        """
        SELECT id, details, created_at
        FROM predictions
        WHERE user_id = %s AND prediction_type = 'career_fit'
        ORDER BY id ASC
        LIMIT 5
        """,
        (user_id,),
    )

    if saved_rows:
        recommendations = []
        saved_interests = []
        for row in saved_rows:
            d = _parse_json_field(row.get("details"), {})
            if isinstance(d, dict):
                if not saved_interests and isinstance(d.get("career_interests"), list):
                    saved_interests = d["career_interests"]
                recommendations.append(
                    {
                        "role_id": d.get("role_id"),
                        "role_title": d.get("role_title"),
                        "category": d.get("category"),
                        "description": d.get("description", ""),
                        "avg_salary_range": d.get("avg_salary_range", ""),
                        "demand_trend": d.get("demand_trend", ""),
                        "education_requirement": d.get("education_requirement", ""),
                        "experience_requirement": d.get("experience_requirement", ""),
                        "suitability_score": d.get("suitability_score"),
                        "ml_confidence_pct": d.get("ml_confidence_pct"),
                        "skill_match_pct": d.get("skill_match_pct"),
                        "matching_skills": d.get("matching_skills", []),
                        "missing_skills": d.get("missing_skills", []),
                        "skills_to_improve": d.get("skills_to_improve", []),
                        "required_skills": d.get("required_skills", []),
                        "career_explanation": d.get("summary", ""),
                        "generated_at": _iso(row.get("created_at")),
                    }
                )

        if saved_interests:
            profile["career_interests"] = saved_interests

        return {
            "profile": {k: v for k, v in profile.items() if k != "model_features"},
            "profile_empty": False,
            "persisted": True,
            "recommendations": recommendations,
            "score_disclaimer": SCORE_DISCLAIMER,
        }

    if profile["profile_empty"]:
        return {
            "profile": {k: v for k, v in profile.items() if k != "model_features"},
            "profile_empty": True,
            "persisted": False,
            "recommendations": [],
            "score_disclaimer": SCORE_DISCLAIMER,
            "message": "No skills, resume data, or career interests found yet. Complete your profile or upload a resume first.",
        }

    # Profile has data but recommendations haven't been saved yet -> compute live via ML model
    top5 = _compute_top_5_recommendations(profile)
    return {
        "profile": {k: v for k, v in profile.items() if k != "model_features"},
        "profile_empty": False,
        "persisted": False,
        "recommendations": top5,
        "score_disclaimer": SCORE_DISCLAIMER,
    }
