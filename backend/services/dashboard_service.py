"""Dashboard intelligence queries backed strictly by MySQL records for the authenticated user."""

import json
from typing import Any

from backend.utils.auth_helpers import _parse_json_field, fetch_safe_user_by_id
from backend.utils.responses import APIError
from database.db import execute_query, execute_write


def _iso(val: Any) -> str | None:
    return val.isoformat() if hasattr(val, "isoformat") else (str(val) if val is not None else None)


def _fetch_resume_section(user_id: int) -> dict[str, Any]:
    count_row = execute_query(
        "SELECT COUNT(*) AS total FROM resumes WHERE user_id = %s",
        (user_id,),
        fetch_one=True,
    )
    total = int((count_row or {}).get("total") or 0)

    latest = execute_query(
        """
        SELECT
            r.id,
            r.file_name,
            r.detected_skills,
            r.missing_skills,
            r.ats_score,
            r.feedback_summary,
            r.created_at,
            cr.title AS target_role
        FROM resumes r
        LEFT JOIN career_roles cr ON r.target_role_id = cr.id
        WHERE r.user_id = %s
        ORDER BY r.created_at DESC, r.id DESC
        LIMIT 1
        """,
        (user_id,),
        fetch_one=True,
    )

    if not latest:
        return {"count": total, "latest": None}

    detected = _parse_json_field(latest.get("detected_skills"), [])
    missing = _parse_json_field(latest.get("missing_skills"), [])
    ats_val = latest.get("ats_score")
    score = float(ats_val) if ats_val is not None and float(ats_val) > 0 else None

    return {
        "count": total,
        "latest": {
            "id": int(latest["id"]),
            "file_name": latest["file_name"],
            "target_role": latest.get("target_role"),
            "ats_score": score,
            "detected_skills": detected if isinstance(detected, list) else [],
            "missing_skills": missing if isinstance(missing, list) else [],
            "feedback_summary": latest.get("feedback_summary") or "",
            "created_at": _iso(latest.get("created_at")),
        },
    }


def _fetch_career_section(user_id: int) -> dict[str, Any]:
    rec_rows = execute_query(
        """
        SELECT id, placement_probability, details, created_at
        FROM predictions
        WHERE user_id = %s AND prediction_type = 'career_fit'
        ORDER BY created_at DESC, id DESC
        LIMIT 10
        """,
        (user_id,),
    )

    role_rows = execute_query(
        "SELECT id, title, category, description, avg_salary_range, demand_trend FROM career_roles ORDER BY id ASC"
    )
    skill_rows = execute_query(
        """
        SELECT rs.role_id, rs.skill_name, rs.required_level, rs.importance
        FROM role_skills rs
        ORDER BY rs.required_level DESC, rs.skill_name ASC
        """
    )

    skills_by_role: dict[int, list[dict[str, Any]]] = {}
    skills_by_title: dict[str, list[dict[str, Any]]] = {}
    role_id_to_title = {int(r["id"]): r["title"] for r in role_rows}

    for s in skill_rows:
        rid = int(s["role_id"])
        entry = {
            "skill_name": s["skill_name"],
            "required_level": int(s["required_level"]),
            "importance": s["importance"],
        }
        skills_by_role.setdefault(rid, []).append(entry)
        title = role_id_to_title.get(rid)
        if title:
            skills_by_title.setdefault(title.lower(), []).append(entry)

    recommendations = []
    for row in rec_rows:
        details = _parse_json_field(row.get("details"), {})
        if not isinstance(details, dict):
            details = {}
        role_title = details.get("role_title") or details.get("career") or details.get("title") or "Recommended Career"
        suitability = details.get("suitability_score")
        if suitability is None and row.get("placement_probability") is not None:
            suitability = float(row["placement_probability"])
        req_skills = details.get("required_skills") or skills_by_title.get(str(role_title).lower(), [])
        recommendations.append(
            {
                "id": int(row["id"]),
                "role_title": role_title,
                "suitability_score": float(suitability) if suitability is not None else None,
                "required_skills": req_skills,
                "summary": details.get("summary") or "",
                "created_at": _iso(row.get("created_at")),
            }
        )

    catalog = [
        {
            "id": int(r["id"]),
            "title": r["title"],
            "category": r["category"],
            "description": r["description"],
            "avg_salary_range": r.get("avg_salary_range"),
            "demand_trend": r.get("demand_trend"),
            "required_skills": skills_by_role.get(int(r["id"]), []),
        }
        for r in role_rows
    ]

    return {
        "count": len(recommendations),
        "recommendations": recommendations,
        "available_roles": catalog,
    }


def _fetch_skill_gap_section(user: dict[str, Any]) -> dict[str, Any]:
    user_id = int(user["id"])
    rows = execute_query(
        """
        SELECT
            sg.id,
            sg.role_id,
            cr.title AS role_title,
            sg.skill_name,
            sg.current_level,
            sg.target_level,
            sg.gap_score,
            sg.priority,
            sg.estimated_hours,
            sg.analyzed_at
        FROM skill_gaps sg
        JOIN career_roles cr ON sg.role_id = cr.id
        WHERE sg.user_id = %s
        ORDER BY sg.gap_score DESC, sg.skill_name ASC
        """,
        (user_id,),
    )

    items = [
        {
            "id": int(r["id"]),
            "role_id": int(r["role_id"]),
            "role_title": r["role_title"],
            "skill_name": r["skill_name"],
            "current_level": int(r["current_level"]),
            "target_level": int(r["target_level"]),
            "gap_score": int(r["gap_score"]),
            "priority": r["priority"],
            "estimated_hours": int(r["estimated_hours"]),
            "analyzed_at": _iso(r.get("analyzed_at")),
        }
        for r in rows
    ]

    missing_skills = [item for item in items if item["gap_score"] > 0]
    met_skills = [item["skill_name"] for item in items if item["gap_score"] == 0]
    existing_skills = list(dict.fromkeys([*(user.get("skills") or []), *met_skills]))

    if items:
        total_target = sum(max(1, i["target_level"]) for i in items)
        total_achieved = sum(min(i["current_level"], i["target_level"]) for i in items)
        completion_pct = round((total_achieved / total_target) * 100)
    else:
        completion_pct = None

    return {
        "total_tracked": len(items),
        "gaps_count": len(missing_skills),
        "existing_skills": existing_skills,
        "missing_skills": missing_skills,
        "items": items,
        "completion_pct": completion_pct,
    }


def _fetch_roadmap_section(user_id: int) -> dict[str, Any]:
    # Prefer structured Phase 7 roadmap_tasks from latest roadmap_plan if present; also include legacy roadmaps rows
    latest_plan = execute_query(
        "SELECT id, target_career FROM roadmap_plans WHERE user_id = %s ORDER BY created_at DESC, id DESC LIMIT 1",
        (user_id,),
        fetch_one=True,
    )
    items: list[dict[str, Any]] = []
    if latest_plan:
        task_rows = execute_query(
            """
            SELECT id, level_name, skill_name, estimated_hours, priority, status, project_suggestion, updated_at
            FROM roadmap_tasks
            WHERE roadmap_id = %s AND user_id = %s
            ORDER BY level_number ASC, week_number ASC, id ASC
            """,
            (latest_plan["id"], user_id),
        )
        for t in task_rows:
            items.append(
                {
                    "id": int(t["id"]),
                    "phase": t["level_name"],
                    "title": f"Master {t['skill_name']}",
                    "topic": t["skill_name"],
                    "estimated_hours": int(round(float(t["estimated_hours"]))),
                    "priority": t["priority"],
                    "is_completed": t["status"] == "completed",
                    "resource_notes": t.get("project_suggestion") or "",
                    "role_title": latest_plan["target_career"],
                    "updated_at": _iso(t.get("updated_at")),
                }
            )

    legacy_rows = execute_query(
        """
        SELECT
            rm.id,
            rm.phase,
            rm.title,
            rm.topic,
            rm.estimated_hours,
            rm.priority,
            rm.is_completed,
            rm.resource_notes,
            rm.updated_at,
            cr.title AS role_title
        FROM roadmaps rm
        LEFT JOIN career_roles cr ON rm.role_id = cr.id
        WHERE rm.user_id = %s
        ORDER BY rm.is_completed ASC, rm.phase ASC, rm.id ASC
        """,
        (user_id,),
    )

    for r in legacy_rows:
        items.append(
            {
                "id": int(r["id"]),
                "phase": r["phase"],
                "title": r["title"],
                "topic": r["topic"],
                "estimated_hours": int(r["estimated_hours"]),
                "priority": r["priority"],
                "is_completed": bool(r["is_completed"]),
                "resource_notes": r.get("resource_notes") or "",
                "role_title": r.get("role_title"),
                "updated_at": _iso(r.get("updated_at")),
            }
        )

    total = len(items)
    completed_items = [i for i in items if i["is_completed"]]
    pending_items = [i for i in items if not i["is_completed"]]
    progress_pct = round((len(completed_items) / total) * 100) if total > 0 else 0

    phase_summary: dict[str, dict[str, int]] = {}
    for item in items:
        bucket = phase_summary.setdefault(item["phase"], {"total": 0, "completed": 0, "hours_remaining": 0})
        bucket["total"] += 1
        if item["is_completed"]:
            bucket["completed"] += 1
        else:
            bucket["hours_remaining"] += item["estimated_hours"]

    return {
        "total": total,
        "completed_count": len(completed_items),
        "pending_count": len(pending_items),
        "progress_pct": progress_pct,
        "items": items,
        "by_phase": [
            {"phase": phase, **stats, "progress_pct": round((stats["completed"] / stats["total"]) * 100)}
            for phase, stats in phase_summary.items()
        ],
    }


def _fetch_interview_section(user_id: int) -> dict[str, Any]:
    phase8_rows = execute_query(
        """
        SELECT
            e.id,
            q.topic AS category,
            q.difficulty,
            q.question_text,
            e.score,
            e.evaluation_source,
            e.evaluated_at AS practiced_at,
            s.target_career AS role_title
        FROM interview_evaluations e
        JOIN interview_questions q ON e.question_id = q.id
        JOIN interview_sessions s ON e.session_id = s.id
        WHERE e.user_id = %s
        ORDER BY e.evaluated_at DESC, e.id DESC
        """,
        (user_id,),
    )

    legacy_rows = execute_query(
        """
        SELECT
            i.id,
            i.category,
            i.difficulty,
            i.question_text,
            i.score,
            i.feedback,
            i.practiced_at,
            cr.title AS role_title
        FROM interviews i
        LEFT JOIN career_roles cr ON i.role_id = cr.id
        WHERE i.user_id = %s
        ORDER BY i.practiced_at DESC, i.id DESC
        """,
        (user_id,),
    )

    combined: list[dict[str, Any]] = []
    for r in phase8_rows:
        score_val = float(r["score"]) if r.get("score") is not None else None
        combined.append(
            {
                "id": int(r["id"]),
                "category": r["category"],
                "difficulty": r["difficulty"],
                "question_text": r["question_text"],
                "score": score_val,
                "is_correct": score_val is not None and score_val >= 70,
                "feedback": f"Source: {r.get('evaluation_source', 'rubric')}",
                "role_title": r.get("role_title"),
                "practiced_at": _iso(r.get("practiced_at")),
            }
        )
    for r in legacy_rows:
        score_val = float(r["score"]) if r.get("score") is not None else None
        combined.append(
            {
                "id": int(r["id"]),
                "category": r["category"],
                "difficulty": r["difficulty"],
                "question_text": r["question_text"],
                "score": score_val,
                "is_correct": score_val is not None and score_val >= 70,
                "feedback": r.get("feedback") or "",
                "role_title": r.get("role_title"),
                "practiced_at": _iso(r.get("practiced_at")),
            }
        )

    total_attempted = len(combined)
    correct_answers = sum(1 for item in combined if item["is_correct"])
    scored = [item["score"] for item in combined if item["score"] is not None]
    average_score = round(sum(scored) / len(scored), 1) if scored else None

    return {
        "total_attempted": total_attempted,
        "correct_answers": correct_answers,
        "average_score": average_score,
        "accuracy_pct": round((correct_answers / total_attempted) * 100) if total_attempted > 0 else 0,
        "history": combined[:10],
    }


def _fetch_performance_predictions(user_id: int) -> list[dict[str, Any]]:
    rows = execute_query(
        """
        SELECT
            id,
            current_cgpa,
            predicted_gpa,
            placement_probability,
            risk_level,
            created_at
        FROM predictions
        WHERE user_id = %s AND prediction_type = 'performance'
        ORDER BY created_at ASC, id ASC
        LIMIT 12
        """,
        (user_id,),
    )
    return [
        {
            "id": int(r["id"]),
            "current_cgpa": float(r["current_cgpa"]) if r.get("current_cgpa") is not None else None,
            "predicted_gpa": float(r["predicted_gpa"]) if r.get("predicted_gpa") is not None else None,
            "placement_probability": float(r["placement_probability"]) if r.get("placement_probability") is not None else None,
            "risk_level": r.get("risk_level"),
            "created_at": _iso(r.get("created_at")),
        }
        for r in rows
    ]


def get_dashboard_activity(user_id: int, limit: int = 12) -> list[dict[str, Any]]:
    """Aggregate real chronological activity logs for the authenticated user across tables."""
    events: list[dict[str, Any]] = []

    resumes = execute_query(
        "SELECT id, file_name, ats_score, created_at FROM resumes WHERE user_id = %s ORDER BY created_at DESC LIMIT 5",
        (user_id,),
    )
    for r in resumes:
        score_text = f"ATS Score: {float(r['ats_score']):.0f}/100" if r.get("ats_score") is not None and float(r["ats_score"]) > 0 else "Uploaded"
        events.append(
            {
                "id": f"resume-{r['id']}",
                "type": "resume",
                "title": f"Resume uploaded: {r['file_name']}",
                "detail": score_text,
                "occurred_at": _iso(r.get("created_at")),
            }
        )

    predictions = execute_query(
        "SELECT id, prediction_type, predicted_gpa, placement_probability, created_at FROM predictions WHERE user_id = %s ORDER BY created_at DESC LIMIT 5",
        (user_id,),
    )
    for p in predictions:
        if p["prediction_type"] == "career_fit":
            title = "Career recommendation generated"
            detail = (
                f"Suitability: {float(p['placement_probability']):.0f}%"
                if p.get("placement_probability") is not None
                else "Career profile analyzed"
            )
        else:
            title = "Academic performance prediction"
            detail = (
                f"Predicted GPA: {float(p['predicted_gpa']):.2f}"
                if p.get("predicted_gpa") is not None
                else "Prediction saved"
            )
        events.append(
            {
                "id": f"prediction-{p['id']}",
                "type": "prediction",
                "title": title,
                "detail": detail,
                "occurred_at": _iso(p.get("created_at")),
            }
        )

    gaps = execute_query(
        "SELECT id, skill_name, gap_score, analyzed_at FROM skill_gaps WHERE user_id = %s ORDER BY analyzed_at DESC LIMIT 5",
        (user_id,),
    )
    for g in gaps:
        events.append(
            {
                "id": f"gap-{g['id']}",
                "type": "skill_gap",
                "title": f"Skill gap evaluated: {g['skill_name']}",
                "detail": f"Gap: {int(g['gap_score'])} pts" if int(g["gap_score"]) > 0 else "Benchmark met",
                "occurred_at": _iso(g.get("analyzed_at")),
            }
        )

    roadmaps = execute_query(
        "SELECT id, title, is_completed, updated_at FROM roadmaps WHERE user_id = %s ORDER BY updated_at DESC LIMIT 5",
        (user_id,),
    )
    for rm in roadmaps:
        events.append(
            {
                "id": f"roadmap-{rm['id']}",
                "type": "roadmap",
                "title": rm["title"],
                "detail": "Completed milestone" if rm["is_completed"] else "Added to learning roadmap",
                "occurred_at": _iso(rm.get("updated_at")),
            }
        )

    iv_sessions = execute_query(
        "SELECT id, interview_type, target_career, overall_score, status, created_at FROM interview_sessions WHERE user_id = %s ORDER BY created_at DESC LIMIT 5",
        (user_id,),
    )
    for s in iv_sessions:
        detail = (
            f"Overall: {float(s['overall_score']):.1f}/100"
            if s.get("overall_score") is not None
            else f"{s['status'].replace('_', ' ').title()}"
        )
        events.append(
            {
                "id": f"iv-session-{s['id']}",
                "type": "interview",
                "title": f"{s['interview_type'].title()} interview ({s.get('target_career') or 'General'})",
                "detail": detail,
                "occurred_at": _iso(s.get("created_at")),
            }
        )

    interviews = execute_query(
        "SELECT id, category, score, practiced_at FROM interviews WHERE user_id = %s ORDER BY practiced_at DESC LIMIT 5",
        (user_id,),
    )
    for iv in interviews:
        detail = f"Score: {float(iv['score']):.0f}%" if iv.get("score") is not None else "Practiced"
        events.append(
            {
                "id": f"interview-{iv['id']}",
                "type": "interview",
                "title": f"Interview practice: {iv['category']}",
                "detail": detail,
                "occurred_at": _iso(iv.get("practiced_at")),
            }
        )

    events.sort(key=lambda item: item.get("occurred_at") or "", reverse=True)
    return events[:limit]


def get_dashboard_overview(user: dict[str, Any]) -> dict[str, Any]:
    """Build the complete MySQL-backed dashboard payload for the authenticated user."""
    user_id = int(user["id"])

    resume_sec = _fetch_resume_section(user_id)
    career_sec = _fetch_career_section(user_id)
    skill_gap_sec = _fetch_skill_gap_section(user)
    roadmap_sec = _fetch_roadmap_section(user_id)
    interview_sec = _fetch_interview_section(user_id)
    perf_predictions = _fetch_performance_predictions(user_id)
    activities = get_dashboard_activity(user_id, limit=8)

    latest_perf = perf_predictions[-1] if perf_predictions else None

    return {
        "user": user,
        "summary": {
            "resumes_count": resume_sec["count"],
            "latest_resume_score": resume_sec["latest"]["ats_score"] if resume_sec["latest"] else None,
            "career_recommendations_count": career_sec["count"],
            "skill_gaps_count": skill_gap_sec["gaps_count"],
            "skill_completion_pct": skill_gap_sec["completion_pct"],
            "roadmap_total": roadmap_sec["total"],
            "roadmap_completed": roadmap_sec["completed_count"],
            "roadmap_progress_pct": roadmap_sec["progress_pct"],
            "interviews_attempted": interview_sec["total_attempted"],
            "interviews_correct": interview_sec["correct_answers"],
            "interview_avg_score": interview_sec["average_score"],
            "latest_predicted_gpa": latest_perf["predicted_gpa"] if latest_perf else None,
            "profile_completion_pct": user.get("profile_completion_pct", 0),
        },
        "sections": {
            "resume_analysis": resume_sec,
            "career_recommendations": career_sec,
            "skill_gap_analysis": skill_gap_sec,
            "learning_roadmap": roadmap_sec,
            "interview_preparation": interview_sec,
        },
        "recent_activity": activities,
    }


def get_dashboard_progress(user: dict[str, Any]) -> dict[str, Any]:
    """Return real Chart.js-ready progress series from MySQL for the authenticated user."""
    user_id = int(user["id"])
    skill_gap_sec = _fetch_skill_gap_section(user)
    roadmap_sec = _fetch_roadmap_section(user_id)
    interview_sec = _fetch_interview_section(user_id)
    resume_sec = _fetch_resume_section(user_id)
    perf_predictions = _fetch_performance_predictions(user_id)

    skill_labels = [item["skill_name"] for item in skill_gap_sec["items"]]
    skill_current = [item["current_level"] for item in skill_gap_sec["items"]]
    skill_target = [item["target_level"] for item in skill_gap_sec["items"]]

    return {
        "skill_proficiency": {
            "labels": skill_labels,
            "current": skill_current,
            "target": skill_target,
        },
        "academic_predictions": perf_predictions,
        "roadmap_phases": roadmap_sec["by_phase"],
        "module_progress": {
            "profile_completion_pct": user.get("profile_completion_pct", 0),
            "roadmap_progress_pct": roadmap_sec["progress_pct"],
            "skill_completion_pct": skill_gap_sec["completion_pct"],
            "interview_accuracy_pct": interview_sec["accuracy_pct"] if interview_sec["total_attempted"] > 0 else None,
            "latest_resume_score": resume_sec["latest"]["ats_score"] if resume_sec["latest"] else None,
        },
    }


def update_dashboard_profile(user_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Update the authenticated user's own profile in MySQL using parameterized SQL."""
    if not isinstance(data, dict):
        raise APIError("Request body must be a valid JSON object.", status_code=400, code="INVALID_PAYLOAD")

    full_name = (data.get("full_name") or "").strip()
    degree = (data.get("degree") or "").strip() or None
    semester = (data.get("semester") or "").strip() or None

    if not full_name or len(full_name) < 2 or len(full_name) > 120:
        raise APIError("Full name must be between 2 and 120 characters.", status_code=400, code="VALIDATION_ERROR")

    cgpa_raw = data.get("cgpa", 0.0)
    try:
        cgpa = round(float(cgpa_raw), 2)
        if cgpa < 0 or cgpa > 10:
            raise ValueError("CGPA out of range")
    except (TypeError, ValueError) as exc:
        raise APIError("CGPA must be a number between 0.00 and 10.00.", status_code=400, code="VALIDATION_ERROR") from exc

    raw_skills = data.get("skills", [])
    if isinstance(raw_skills, str):
        skills = [s.strip() for s in raw_skills.split(",") if s.strip()]
    elif isinstance(raw_skills, list):
        skills = [str(s).strip() for s in raw_skills if str(s).strip()]
    else:
        raise APIError("Skills must be a list or comma-separated string.", status_code=400, code="VALIDATION_ERROR")

    target_role_id = data.get("target_role_id")
    if target_role_id in ("", None):
        target_role_id = None
    else:
        try:
            target_role_id = int(target_role_id)
        except (TypeError, ValueError) as exc:
            raise APIError("Invalid target_role_id.", status_code=400, code="VALIDATION_ERROR") from exc
        role_exists = execute_query("SELECT id FROM career_roles WHERE id = %s LIMIT 1", (target_role_id,), fetch_one=True)
        if not role_exists:
            raise APIError("Selected target career role does not exist.", status_code=400, code="INVALID_ROLE")

    execute_write(
        """
        UPDATE users
        SET full_name = %s,
            degree = %s,
            semester = %s,
            cgpa = %s,
            skills = %s,
            target_role_id = %s
        WHERE id = %s
        """,
        (
            full_name,
            degree[:120] if degree else None,
            semester[:40] if semester else None,
            cgpa,
            json.dumps(skills),
            target_role_id,
            user_id,
        ),
    )

    updated = fetch_safe_user_by_id(user_id)
    if not updated:
        raise APIError("User not found.", status_code=404, code="USER_NOT_FOUND")
    return updated
