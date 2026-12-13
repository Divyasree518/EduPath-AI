"""Personalized AI Learning Roadmap Generator & Study Plan Service."""

from datetime import date, datetime, timezone
import json
import logging
import os
import re
from typing import Any

from flask import current_app

from backend.services.gemini_service import get_gemini_model
from backend.services.skill_gap_service import SKILL_KNOWLEDGE, collect_and_sync_student_skills
from backend.utils.auth_helpers import _parse_json_field
from backend.utils.responses import APIError
from database.db import execute_query, execute_write
from ml.data.career_catalog import CATALOG_BY_TITLE

logger = logging.getLogger(__name__)

LEVEL_NAMES = {
    1: "Level 1: Beginner",
    2: "Level 2: Intermediate",
    3: "Level 3: Advanced",
    4: "Level 4: Projects and Career Preparation",
}

URL_PATTERN = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)

# Career-specific 4-level topic allocations (so each path stays strictly relevant)
CAREER_LEVEL_TOPICS: dict[str, dict[int, list[str]]] = {
    "Python Developer": {
        1: ["Python", "Git", "SQL"],
        2: ["Flask", "Django", "REST APIs"],
        3: ["PostgreSQL", "Docker", "Pytest"],
    },
    "Java Developer": {
        1: ["Java", "Git", "Data Structures"],
        2: ["Spring Boot", "SQL", "REST APIs"],
        3: ["MySQL", "Docker", "System Design"],
    },
    "Full Stack Developer": {
        1: ["HTML", "CSS", "JavaScript", "Git"],
        2: ["React", "Node.js", "SQL"],
        3: ["TypeScript", "REST APIs", "Docker"],
    },
    "Data Analyst": {
        1: ["SQL", "Python", "Statistics"],
        2: ["Pandas", "Tableau", "Power BI"],
        3: ["NumPy", "Matplotlib", "A/B Testing"],
    },
    "Data Scientist": {
        1: ["Python", "SQL", "Statistics"],
        2: ["Pandas", "NumPy", "Scikit-learn"],
        3: ["Feature Engineering", "A/B Testing", "Matplotlib"],
    },
    "Machine Learning Engineer": {
        1: ["Python", "SQL", "Pandas"],
        2: ["Scikit-learn", "Machine Learning", "NumPy"],
        3: ["Deep Learning", "TensorFlow", "PyTorch", "Docker"],
    },
    "AI Engineer": {
        1: ["Python", "Git", "REST APIs"],
        2: ["NLP", "spaCy", "Deep Learning"],
        3: ["Gemini API", "LangChain", "PyTorch"],
    },
    "Software Engineer": {
        1: ["Python", "Java", "Git"],
        2: ["Data Structures", "Algorithms", "SQL"],
        3: ["System Design", "REST APIs", "Docker"],
    },
    "Cybersecurity Analyst": {
        1: ["Linux", "Python", "Network Security"],
        2: ["Cybersecurity", "SIEM", "SQL"],
        3: ["Penetration Testing", "OWASP", "Cloud Security"],
    },
    "Cloud Engineer": {
        1: ["Linux", "Python", "Git"],
        2: ["AWS", "Docker", "CI/CD"],
        3: ["Kubernetes", "Terraform", "System Design"],
    },
}


def _iso(val: Any) -> str | None:
    return val.isoformat() if hasattr(val, "isoformat") else (str(val) if val is not None else None)


def _strip_urls(text: str) -> str:
    return URL_PATTERN.sub("[local study resource]", str(text or "")).strip()


def _gather_student_context(user: dict[str, Any], target_role_id=None, target_career: str | None = None) -> dict[str, Any]:
    """Gather real authenticated student data across Profile, Resume, Career Engine, Skill Gap & Performance."""
    user_id = int(user["id"])
    skill_profile = collect_and_sync_student_skills(user)
    student_skills = skill_profile["skills"]
    owned_lower = {s["skill_name"].lower(): s for s in student_skills}

    # Resolve target career from MySQL career_roles
    role_row = None
    if target_role_id not in (None, ""):
        try:
            rid = int(target_role_id)
        except (TypeError, ValueError) as exc:
            raise APIError("Invalid target_role_id.", status_code=400, code="VALIDATION_ERROR") from exc
        role_row = execute_query("SELECT * FROM career_roles WHERE id = %s LIMIT 1", (rid,), fetch_one=True)
        if not role_row:
            raise APIError("Selected target career role does not exist.", status_code=404, code="ROLE_NOT_FOUND")
    elif target_career:
        role_row = execute_query(
            "SELECT * FROM career_roles WHERE LOWER(title) = LOWER(%s) LIMIT 1",
            (target_career.strip(),),
            fetch_one=True,
        )
    elif user.get("target_role_id"):
        role_row = execute_query(
            "SELECT * FROM career_roles WHERE id = %s LIMIT 1",
            (int(user["target_role_id"]),),
            fetch_one=True,
        )

    if not role_row:
        if target_career:
            raise APIError(f"Career '{target_career}' was not found in career_roles.", status_code=404, code="ROLE_NOT_FOUND")
        role_row = execute_query("SELECT * FROM career_roles ORDER BY id ASC LIMIT 1", fetch_one=True)
        if not role_row:
            raise APIError("Career roles catalog is empty in MySQL.", status_code=500, code="CATALOG_EMPTY")

    role_id = int(role_row["id"])
    role_title = role_row["title"]

    req_rows = execute_query(
        "SELECT skill_name, required_level, importance FROM role_skills WHERE role_id = %s ORDER BY required_level DESC",
        (role_id,),
    )
    required_skills = [r["skill_name"] for r in req_rows]

    # Latest Skill Gap Analysis for this role
    latest_gap = execute_query(
        """
        SELECT missing_skills, partially_matched_skills, match_percentage
        FROM skill_gap_analyses
        WHERE user_id = %s AND role_id = %s
        ORDER BY analyzed_at DESC, id DESC
        LIMIT 1
        """,
        (user_id, role_id),
        fetch_one=True,
    )
    gap_missing_names: list[str] = []
    if latest_gap:
        raw_missing = _parse_json_field(latest_gap.get("missing_skills"), [])
        raw_partial = _parse_json_field(latest_gap.get("partially_matched_skills"), [])
        gap_missing_names = [
            m["skill_name"] for m in [*raw_missing, *raw_partial] if isinstance(m, dict) and m.get("skill_name")
        ]

    # Compute missing required skills directly if no saved gap analysis exists for this role
    missing_skills = list(
        dict.fromkeys([*gap_missing_names, *[s for s in required_skills if s.lower() not in owned_lower]])
    )

    # Latest Resume & Performance signals
    latest_resume = execute_query(
        "SELECT file_name, ats_score FROM resumes WHERE user_id = %s ORDER BY created_at DESC, id DESC LIMIT 1",
        (user_id,),
        fetch_one=True,
    )
    latest_perf = execute_query(
        "SELECT predicted_gpa, risk_level FROM predictions WHERE user_id = %s AND prediction_type = 'performance' ORDER BY created_at DESC, id DESC LIMIT 1",
        (user_id,),
        fetch_one=True,
    )
    latest_career_rec = execute_query(
        "SELECT details FROM predictions WHERE user_id = %s AND prediction_type = 'career_fit' ORDER BY id ASC LIMIT 5",
        (user_id,),
    )
    recommended_roles = []
    for cr in latest_career_rec:
        d = _parse_json_field(cr.get("details"), {})
        if isinstance(d, dict) and d.get("role_title"):
            recommended_roles.append(d["role_title"])

    return {
        "user_id": user_id,
        "role_id": role_id,
        "role_title": role_title,
        "role_description": role_row.get("description") or "",
        "required_skills": required_skills,
        "existing_skills": [s["skill_name"] for s in student_skills],
        "owned_map": owned_lower,
        "missing_skills": missing_skills,
        "latest_resume": latest_resume,
        "latest_perf": latest_perf,
        "recommended_roles": recommended_roles,
    }


def _build_rule_based_tasks(ctx: dict[str, Any], proficiency_level: str, learning_goals: str) -> tuple[str, list[dict[str, Any]]]:
    """Generate a deterministic, career-tailored 4-level curriculum grounded in student's actual gaps."""
    role_title = ctx["role_title"]
    owned_map = ctx["owned_map"]
    missing_lower = {s.lower() for s in ctx["missing_skills"]}

    level_topics = CAREER_LEVEL_TOPICS.get(role_title)
    if not level_topics:
        reqs = ctx["required_skills"] or ["Python", "SQL", "Git"]
        mid = max(1, len(reqs) // 2)
        level_topics = {1: reqs[:mid], 2: reqs[mid:], 3: ["System Design", "Docker"]}

    # Adjust hours gently by proficiency without inventing skills
    hours_mult = {"beginner": 1.2, "intermediate": 1.0, "advanced": 0.8}[proficiency_level]

    tasks: list[dict[str, Any]] = []
    for level_num in (1, 2, 3):
        topics = level_topics.get(level_num, [])
        for skill in topics:
            is_missing = skill.lower() in missing_lower or skill.lower() not in owned_map
            base_hours = 6.0 if level_num == 1 else (8.0 if level_num == 2 else 10.0)
            est_hours = round(max(2.0, (base_hours * hours_mult) if is_missing else max(2.0, base_hours * 0.4)), 1)
            priority = "high" if is_missing else "low"

            meta = SKILL_KNOWLEDGE.get(skill, {})
            desc = meta.get("description") or f"Core {skill} concepts and applied workflows for {role_title}."
            why = meta.get("why_it_matters") or f"Required for production {role_title} engineering."
            proj = meta.get("project") or f"Build a focused mini-project applying {skill} in a {role_title} context."

            prereqs = ["Basic problem solving"] if level_num == 1 else level_topics.get(level_num - 1, [])[:2]
            status_note = "Missing skill gap — core focus." if is_missing else "Already in your profile — quick review & consolidation."

            tasks.append(
                {
                    "level_number": level_num,
                    "level_name": LEVEL_NAMES[level_num],
                    "skill_name": skill,
                    "description": f"{desc} ({status_note})",
                    "priority": priority,
                    "estimated_hours": est_hours,
                    "learning_objectives": [
                        f"Understand core principles and patterns of {skill}",
                        f"Apply {skill} to build reliable {role_title} workflows ({why})",
                    ],
                    "prerequisites": prereqs,
                    "practical_exercises": [
                        f"Complete 3 guided implementation drills focused on {skill}",
                        f"Write automated tests or validation checks for a {skill} module",
                    ],
                    "project_suggestion": proj,
                    "completion_criteria": f"Deliver working code and documentation for: {proj}",
                }
            )

    # Level 4: Projects and Career Preparation (always tailored to role_title)
    tasks.extend(
        [
            {
                "level_number": 4,
                "level_name": LEVEL_NAMES[4],
                "skill_name": f"{role_title} Capstone Portfolio Project",
                "description": f"Design, implement, and test an end-to-end portfolio project targeting {role_title}.",
                "priority": "high",
                "estimated_hours": round(12.0 * hours_mult, 1),
                "learning_objectives": [
                    f"Integrate your {role_title} stack into a single deployable solution",
                    "Write clean modular code, tests, and architecture documentation",
                ],
                "prerequisites": level_topics.get(3, [])[:2],
                "practical_exercises": [
                    "Define schema/architecture and implement core application endpoints",
                    "Add automated pytest/unit tests and measure baseline performance",
                ],
                "project_suggestion": f"Build a full-featured {role_title} capstone with README and reproducible setup.",
                "completion_criteria": "Capstone runs end-to-end locally with passing automated tests.",
            },
            {
                "level_number": 4,
                "level_name": LEVEL_NAMES[4],
                "skill_name": "GitHub Portfolio & Resume Alignment",
                "description": f"Refine GitHub repositories, technical READMEs, and ATS resume bullets for {role_title}.",
                "priority": "medium",
                "estimated_hours": 4.0,
                "learning_objectives": [
                    "Present quantified project impact and verified skills clearly",
                    "Ensure resume keywords align with target role requirements",
                ],
                "prerequisites": [f"{role_title} Capstone Portfolio Project"],
                "practical_exercises": [
                    "Audit 2 repositories for clean README setup steps and architecture notes",
                    "Run the EduPath AI Resume Analyzer on your updated resume",
                ],
                "project_suggestion": "Publish clean technical case studies in repository READMEs.",
                "completion_criteria": "Updated resume reflects completed capstone and verified skills.",
            },
            {
                "level_number": 4,
                "level_name": LEVEL_NAMES[4],
                "skill_name": f"{role_title} Technical & Behavioral Interview Prep",
                "description": f"Practice role-specific technical concepts, architecture tradeoffs, and STAR stories for {role_title}.",
                "priority": "high",
                "estimated_hours": 6.0,
                "learning_objectives": [
                    f"Articulate {role_title} technical decisions clearly under timed conditions",
                    "Structure behavioral answers using the STAR framework",
                ],
                "prerequisites": ["GitHub Portfolio & Resume Alignment"],
                "practical_exercises": [
                    f"Complete 5 timed technical questions tailored to {role_title}",
                    "Conduct 2 mock behavioral walkthroughs of your capstone project",
                ],
                "project_suggestion": "Compile a personal interview review sheet covering your projects and core concepts.",
                "completion_criteria": "Consistently explain project architecture, metrics, and core skills.",
            },
        ]
    )

    goals_note = f" Goal focus: {learning_goals}." if learning_goals else ""
    summary = (
        f"Personalized 4-level roadmap for {role_title} ({proficiency_level} track). "
        f"Prioritizes {len(ctx['missing_skills'])} missing skill(s) alongside your "
        f"{len(ctx['existing_skills'])} existing skill(s).{goals_note}"
    )
    return summary, tasks


def _validate_ai_roadmap_payload(parsed: Any) -> tuple[str, list[dict[str, Any]]] | None:
    """Strictly validate Gemini JSON structure and strip any fabricated URLs."""
    if not isinstance(parsed, dict):
        return None
    summary = _strip_urls(parsed.get("roadmap_summary") or "")
    raw_tasks = parsed.get("tasks")
    if not summary or not isinstance(raw_tasks, list) or len(raw_tasks) < 4:
        return None

    validated_tasks: list[dict[str, Any]] = []
    for item in raw_tasks[:16]:
        if not isinstance(item, dict):
            return None
        try:
            lvl = int(item.get("level_number"))
            hours = float(item.get("estimated_hours"))
        except (TypeError, ValueError):
            return None
        if lvl not in LEVEL_NAMES or hours <= 0 or hours > 40:
            return None

        skill_name = _strip_urls(item.get("skill_name") or "")
        desc = _strip_urls(item.get("description") or "")
        prio = str(item.get("priority") or "").strip().lower()
        if not skill_name or not desc or prio not in {"high", "medium", "low"}:
            return None

        objectives = [_strip_urls(o) for o in (item.get("learning_objectives") or []) if str(o).strip()]
        prereqs = [_strip_urls(p) for p in (item.get("prerequisites") or []) if str(p).strip()]
        exercises = [_strip_urls(e) for e in (item.get("practical_exercises") or []) if str(e).strip()]
        project = _strip_urls(item.get("project_suggestion") or "")
        criteria = _strip_urls(item.get("completion_criteria") or "")

        if not objectives or not exercises or not project or not criteria:
            return None

        validated_tasks.append(
            {
                "level_number": lvl,
                "level_name": LEVEL_NAMES[lvl],
                "skill_name": skill_name[:120],
                "description": desc,
                "priority": prio,
                "estimated_hours": round(hours, 1),
                "learning_objectives": objectives[:4],
                "prerequisites": prereqs[:4],
                "practical_exercises": exercises[:4],
                "project_suggestion": project,
                "completion_criteria": criteria,
            }
        )

    levels_present = {t["level_number"] for t in validated_tasks}
    if not {1, 2, 3, 4}.issubset(levels_present):
        return None

    return summary, validated_tasks


def _generate_with_gemini_or_fallback(
    ctx: dict[str, Any],
    proficiency_level: str,
    learning_goals: str,
    duration_weeks: int,
) -> tuple[str, list[dict[str, Any]], str]:
    """Generate personalized roadmap via Gemini API when configured, with deterministic fallback."""
    rule_summary, rule_tasks = _build_rule_based_tasks(ctx, proficiency_level, learning_goals)

    api_key = ""
    try:
        api_key = (current_app.config.get("GEMINI_API_KEY") or "").strip()
    except RuntimeError:
        api_key = (os.getenv("GEMINI_API_KEY") or "").strip()

    if not api_key:
        return rule_summary, rule_tasks, "rule_based"

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = f"""
You are a senior technical mentor building a personalized 4-level learning roadmap.
Use ONLY the student's actual context below. NEVER invent student skills, course URLs, external links, or certifications.

Target Career: {ctx['role_title']}
Proficiency Track: {proficiency_level}
Duration: {duration_weeks} weeks
Student Existing Skills: {ctx['existing_skills']}
Missing Skills to Prioritize: {ctx['missing_skills']}
Student Learning Goals: {learning_goals or 'Job readiness and portfolio development'}

Organize tasks across ALL 4 levels:
1: Beginner (fundamentals & essential tools)
2: Intermediate (frameworks, databases, practical implementation)
3: Advanced (advanced architecture & industry practices)
4: Projects and Career Preparation (capstone project, GitHub/resume polish, interview prep)

Return ONLY valid JSON matching this schema:
{{
  "roadmap_summary": "2-sentence personalized summary",
  "tasks": [
    {{
      "level_number": 1,
      "skill_name": "...",
      "description": "...",
      "priority": "high|medium|low",
      "estimated_hours": 6,
      "learning_objectives": ["...", "..."],
      "prerequisites": ["..."],
      "practical_exercises": ["...", "..."],
      "project_suggestion": "...",
      "completion_criteria": "..."
    }}
  ]
}}
""".strip()

        resp = client.models.generate_content(
            model=get_gemini_model(),
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3),
        )
        parsed = json.loads((resp.text or "").strip())
        validated = _validate_ai_roadmap_payload(parsed)
        if validated:
            summary, tasks = validated
            return summary, tasks, "gemini"
        logger.warning("Gemini roadmap response failed schema validation; using rule-based fallback.")
    except Exception as exc:
        logger.warning("Gemini roadmap API failed; using rule-based fallback: %s", exc)

    return rule_summary, rule_tasks, "rule_based"


def _build_weekly_schedule(
    tasks: list[dict[str, Any]],
    duration_weeks: int,
    daily_hours: float,
    weekly_days: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Allocate learning items realistically across weeks with revision periods & milestones."""
    weekly_capacity = round(daily_hours * weekly_days, 1)
    sorted_tasks = sorted(tasks, key=lambda t: (t["level_number"], {"high": 0, "medium": 1, "low": 2}[t["priority"]]))

    weeks: list[dict[str, Any]] = [
        {
            "week_number": w,
            "focus_level": "",
            "topics": [],
            "allocated_hours": 0.0,
            "capacity_hours": weekly_capacity,
            "daily_tasks": [],
            "revision_block": None,
            "project_target": None,
        }
        for w in range(1, duration_weeks + 1)
    ]

    week_idx = 0
    for task in sorted_tasks:
        # Advance week if current week is full and there are weeks remaining
        while week_idx < duration_weeks - 1 and (
            weeks[week_idx]["allocated_hours"] > 0
            and weeks[week_idx]["allocated_hours"] + task["estimated_hours"] > weekly_capacity * 1.15
        ):
            week_idx += 1

        task["week_number"] = week_idx + 1
        wk = weeks[week_idx]
        wk["topics"].append(task["skill_name"])
        wk["allocated_hours"] = round(wk["allocated_hours"] + task["estimated_hours"], 1)
        if not wk["focus_level"]:
            wk["focus_level"] = task["level_name"]

        per_day = round(min(daily_hours, max(0.5, task["estimated_hours"] / max(1, weekly_days))), 1)
        wk["daily_tasks"].append(f"{task['skill_name']}: ~{per_day}h/study day — {task['practical_exercises'][0]}")
        if task["level_number"] == 4:
            wk["project_target"] = task["project_suggestion"]

    # Add revision blocks every 3rd week and on the final week
    for wk in weeks:
        w = wk["week_number"]
        if not wk["focus_level"]:
            wk["focus_level"] = LEVEL_NAMES[4] if w == duration_weeks else "Revision & Practice"
        if w % 3 == 0 or w == duration_weeks:
            wk["revision_block"] = f"Week {w} Revision: Review prior topics, debug exercises, and consolidate notes."

    # Build 4 level milestones anchored to actual max week of each level
    milestones = []
    for lvl in (1, 2, 3, 4):
        lvl_tasks = [t for t in sorted_tasks if t["level_number"] == lvl]
        if lvl_tasks:
            target_wk = max(t["week_number"] for t in lvl_tasks)
            milestones.append(
                {
                    "title": f"Complete {LEVEL_NAMES[lvl]}",
                    "target_week": target_wk,
                    "description": f"Finish all {len(lvl_tasks)} module(s): {', '.join(t['skill_name'] for t in lvl_tasks[:4])}.",
                }
            )

    return weeks, milestones


def _validate_generation_inputs(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise APIError("Request body must be a valid JSON object.", status_code=400, code="INVALID_PAYLOAD")

    proficiency = (payload.get("proficiency_level") or "beginner").strip().lower()
    if proficiency not in {"beginner", "intermediate", "advanced"}:
        raise APIError(
            "proficiency_level must be one of: beginner, intermediate, advanced.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    try:
        daily_hours = float(payload.get("daily_study_hours", 2.0))
    except (TypeError, ValueError) as exc:
        raise APIError("daily_study_hours must be a valid number.", status_code=400, code="VALIDATION_ERROR") from exc
    if daily_hours < 0.5 or daily_hours > 8.0:
        raise APIError(
            "daily_study_hours must be between 0.5 and 8.0 hours to keep the study plan realistic.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    try:
        weekly_days = int(payload.get("weekly_study_days", 5))
    except (TypeError, ValueError) as exc:
        raise APIError("weekly_study_days must be an integer.", status_code=400, code="VALIDATION_ERROR") from exc
    if weekly_days < 1 or weekly_days > 7:
        raise APIError("weekly_study_days must be between 1 and 7.", status_code=400, code="VALIDATION_ERROR")

    try:
        duration_weeks = int(payload.get("duration_weeks", 8))
    except (TypeError, ValueError) as exc:
        raise APIError("duration_weeks must be an integer.", status_code=400, code="VALIDATION_ERROR") from exc
    if duration_weeks < 2 or duration_weeks > 24:
        raise APIError("duration_weeks must be between 2 and 24 weeks.", status_code=400, code="VALIDATION_ERROR")

    target_date_str = (payload.get("target_completion_date") or "").strip() or None
    if target_date_str:
        try:
            parsed_date = date.fromisoformat(target_date_str)
        except ValueError as exc:
            raise APIError("target_completion_date must be YYYY-MM-DD.", status_code=400, code="VALIDATION_ERROR") from exc
        if parsed_date < date.today():
            raise APIError("target_completion_date cannot be in the past.", status_code=400, code="VALIDATION_ERROR")

    learning_goals = (payload.get("learning_goals") or "").strip()[:500]

    return {
        "target_role_id": payload.get("target_role_id"),
        "target_career": payload.get("target_career"),
        "proficiency_level": proficiency,
        "daily_study_hours": round(daily_hours, 2),
        "weekly_study_days": weekly_days,
        "duration_weeks": duration_weeks,
        "target_completion_date": target_date_str,
        "learning_goals": learning_goals,
    }


def generate_personalized_roadmap(user: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """Generate and persist a personalized 4-level learning roadmap without overwriting previous ones."""
    params = _validate_generation_inputs(payload)
    ctx = _gather_student_context(
        user,
        target_role_id=params["target_role_id"],
        target_career=params["target_career"],
    )

    summary, tasks, source = _generate_with_gemini_or_fallback(
        ctx=ctx,
        proficiency_level=params["proficiency_level"],
        learning_goals=params["learning_goals"],
        duration_weeks=params["duration_weeks"],
    )

    weekly_schedule, milestones = _build_weekly_schedule(
        tasks=tasks,
        duration_weeks=params["duration_weeks"],
        daily_hours=params["daily_study_hours"],
        weekly_days=params["weekly_study_days"],
    )

    title = f"{ctx['role_title']} — {params['duration_weeks']}-Week Learning Roadmap"
    user_id = int(user["id"])

    plan_res = execute_write(
        """
        INSERT INTO roadmap_plans (
            user_id, role_id, target_career, title, proficiency_level,
            duration_weeks, daily_study_hours, weekly_study_days,
            target_completion_date, learning_goals, generation_source,
            roadmap_summary, weekly_schedule
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            ctx["role_id"],
            ctx["role_title"],
            title[:200],
            params["proficiency_level"],
            params["duration_weeks"],
            params["daily_study_hours"],
            params["weekly_study_days"],
            params["target_completion_date"],
            params["learning_goals"] or None,
            source,
            summary,
            json.dumps(weekly_schedule),
        ),
    )
    roadmap_id = int(plan_res["lastrowid"])

    for task in tasks:
        execute_write(
            """
            INSERT INTO roadmap_tasks (
                roadmap_id, user_id, level_number, level_name, week_number,
                skill_name, description, priority, estimated_hours,
                learning_objectives, prerequisites, practical_exercises,
                project_suggestion, completion_criteria, status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')
            """,
            (
                roadmap_id,
                user_id,
                task["level_number"],
                task["level_name"],
                task["week_number"],
                task["skill_name"],
                task["description"],
                task["priority"],
                task["estimated_hours"],
                json.dumps(task["learning_objectives"]),
                json.dumps(task["prerequisites"]),
                json.dumps(task["practical_exercises"]),
                task["project_suggestion"],
                task["completion_criteria"],
            ),
        )

    for ms in milestones:
        execute_write(
            """
            INSERT INTO roadmap_milestones (roadmap_id, user_id, title, target_week, description, is_achieved)
            VALUES (%s, %s, %s, %s, %s, FALSE)
            """,
            (roadmap_id, user_id, ms["title"], ms["target_week"], ms["description"]),
        )

    return get_roadmap_detail(user_id, roadmap_id)


def _compute_progress_metrics(tasks: list[dict[str, Any]], milestones: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(tasks)
    completed = [t for t in tasks if t["status"] == "completed"]
    in_progress = [t for t in tasks if t["status"] == "in_progress"]
    pending = [t for t in tasks if t["status"] == "pending"]

    total_hours = round(sum(t["estimated_hours"] for t in tasks), 1)
    completed_hours = round(sum(t["estimated_hours"] for t in completed), 1)
    remaining_hours = round(max(0.0, total_hours - completed_hours), 1)
    completion_pct = round((len(completed) / total) * 100.0, 1) if total > 0 else 0.0

    by_level = []
    for lvl_num, lvl_name in LEVEL_NAMES.items():
        lvl_tasks = [t for t in tasks if t["level_number"] == lvl_num]
        lvl_done = [t for t in lvl_tasks if t["status"] == "completed"]
        by_level.append(
            {
                "level_number": lvl_num,
                "level_name": lvl_name,
                "total": len(lvl_tasks),
                "completed": len(lvl_done),
                "progress_pct": round((len(lvl_done) / len(lvl_tasks)) * 100.0, 1) if lvl_tasks else 0.0,
            }
        )

    achieved_ms = sum(1 for m in milestones if m["is_achieved"])
    return {
        "total_tasks": total,
        "completed_tasks": len(completed),
        "in_progress_tasks": len(in_progress),
        "pending_tasks": len(pending),
        "completion_percentage": completion_pct,
        "total_hours": total_hours,
        "completed_hours": completed_hours,
        "remaining_hours": remaining_hours,
        "by_level": by_level,
        "milestones_total": len(milestones),
        "milestones_achieved": achieved_ms,
    }


def get_roadmap_detail(user_id: int, roadmap_id: int) -> dict[str, Any]:
    """Return a single roadmap with tasks, milestones, weekly schedule, and real progress."""
    plan = execute_query(
        "SELECT * FROM roadmap_plans WHERE id = %s AND user_id = %s LIMIT 1",
        (roadmap_id, user_id),
        fetch_one=True,
    )
    if not plan:
        raise APIError("Roadmap not found.", status_code=404, code="ROADMAP_NOT_FOUND")

    task_rows = execute_query(
        """
        SELECT * FROM roadmap_tasks
        WHERE roadmap_id = %s AND user_id = %s
        ORDER BY level_number ASC, week_number ASC, id ASC
        """,
        (roadmap_id, user_id),
    )
    milestone_rows = execute_query(
        """
        SELECT * FROM roadmap_milestones
        WHERE roadmap_id = %s AND user_id = %s
        ORDER BY target_week ASC, id ASC
        """,
        (roadmap_id, user_id),
    )

    tasks = [
        {
            "id": int(t["id"]),
            "roadmap_id": int(t["roadmap_id"]),
            "level_number": int(t["level_number"]),
            "level_name": t["level_name"],
            "week_number": int(t["week_number"]),
            "skill_name": t["skill_name"],
            "description": t["description"],
            "priority": t["priority"],
            "estimated_hours": float(t["estimated_hours"]),
            "learning_objectives": _parse_json_field(t.get("learning_objectives"), []),
            "prerequisites": _parse_json_field(t.get("prerequisites"), []),
            "practical_exercises": _parse_json_field(t.get("practical_exercises"), []),
            "project_suggestion": t.get("project_suggestion") or "",
            "completion_criteria": t.get("completion_criteria") or "",
            "status": t["status"],
            "completed_at": _iso(t.get("completed_at")),
        }
        for t in task_rows
    ]

    milestones = [
        {
            "id": int(m["id"]),
            "roadmap_id": int(m["roadmap_id"]),
            "title": m["title"],
            "target_week": int(m["target_week"]),
            "description": m.get("description") or "",
            "is_achieved": bool(m["is_achieved"]),
            "achieved_at": _iso(m.get("achieved_at")),
        }
        for m in milestone_rows
    ]

    progress = _compute_progress_metrics(tasks, milestones)
    weekly_schedule = _parse_json_field(plan.get("weekly_schedule"), [])

    return {
        "id": int(plan["id"]),
        "role_id": int(plan["role_id"]) if plan.get("role_id") is not None else None,
        "target_career": plan["target_career"],
        "title": plan["title"],
        "proficiency_level": plan["proficiency_level"],
        "duration_weeks": int(plan["duration_weeks"]),
        "daily_study_hours": float(plan["daily_study_hours"]),
        "weekly_study_days": int(plan["weekly_study_days"]),
        "target_completion_date": _iso(plan.get("target_completion_date")),
        "learning_goals": plan.get("learning_goals") or "",
        "generation_source": plan["generation_source"],
        "roadmap_summary": plan.get("roadmap_summary") or "",
        "weekly_schedule": weekly_schedule,
        "tasks": tasks,
        "milestones": milestones,
        "progress": progress,
        "created_at": _iso(plan.get("created_at")),
    }


def get_current_roadmap(user_id: int) -> dict[str, Any]:
    """Return the latest roadmap for the authenticated student, or honest empty state."""
    latest = execute_query(
        "SELECT id FROM roadmap_plans WHERE user_id = %s ORDER BY created_at DESC, id DESC LIMIT 1",
        (user_id,),
        fetch_one=True,
    )
    if not latest:
        return {"has_roadmap": False, "roadmap": None}
    return {"has_roadmap": True, "roadmap": get_roadmap_detail(user_id, int(latest["id"]))}


def get_roadmap_history(user_id: int) -> list[dict[str, Any]]:
    """Return all roadmaps created by the authenticated student with real completion metrics."""
    plans = execute_query(
        """
        SELECT
            rp.id,
            rp.target_career,
            rp.title,
            rp.proficiency_level,
            rp.duration_weeks,
            rp.daily_study_hours,
            rp.generation_source,
            rp.created_at,
            COUNT(rt.id) AS total_tasks,
            COALESCE(SUM(CASE WHEN rt.status = 'completed' THEN 1 ELSE 0 END), 0) AS completed_tasks
        FROM roadmap_plans rp
        LEFT JOIN roadmap_tasks rt ON rt.roadmap_id = rp.id
        WHERE rp.user_id = %s
        GROUP BY rp.id
        ORDER BY rp.created_at DESC, rp.id DESC
        """,
        (user_id,),
    )
    return [
        {
            "id": int(p["id"]),
            "target_career": p["target_career"],
            "title": p["title"],
            "proficiency_level": p["proficiency_level"],
            "duration_weeks": int(p["duration_weeks"]),
            "daily_study_hours": float(p["daily_study_hours"]),
            "generation_source": p["generation_source"],
            "total_tasks": int(p["total_tasks"]),
            "completed_tasks": int(p["completed_tasks"]),
            "completion_percentage": (
                round((int(p["completed_tasks"]) / int(p["total_tasks"])) * 100.0, 1)
                if int(p["total_tasks"]) > 0
                else 0.0
            ),
            "created_at": _iso(p.get("created_at")),
        }
        for p in plans
    ]


def update_task_status(user_id: int, roadmap_id: int, task_id: int, status: str) -> dict[str, Any]:
    """Update a user-owned task status and auto-update corresponding level milestone."""
    norm_status = (status or "").strip().lower()
    if norm_status not in {"pending", "in_progress", "completed"}:
        raise APIError(
            "status must be one of: pending, in_progress, completed.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    task = execute_query(
        "SELECT id, level_number FROM roadmap_tasks WHERE id = %s AND roadmap_id = %s AND user_id = %s LIMIT 1",
        (task_id, roadmap_id, user_id),
        fetch_one=True,
    )
    if not task:
        raise APIError("Roadmap task not found.", status_code=404, code="TASK_NOT_FOUND")

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    completed_at = now_utc if norm_status == "completed" else None

    execute_write(
        "UPDATE roadmap_tasks SET status = %s, completed_at = %s WHERE id = %s AND roadmap_id = %s AND user_id = %s",
        (norm_status, completed_at, task_id, roadmap_id, user_id),
    )

    # Auto-sync level milestone achievement based on actual task completions
    lvl_num = int(task["level_number"])
    lvl_stats = execute_query(
        """
        SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END), 0) AS done
        FROM roadmap_tasks
        WHERE roadmap_id = %s AND user_id = %s AND level_number = %s
        """,
        (roadmap_id, user_id, lvl_num),
        fetch_one=True,
    )
    if lvl_stats and int(lvl_stats["total"]) > 0:
        all_done = int(lvl_stats["done"]) == int(lvl_stats["total"])
        lvl_title = f"Complete {LEVEL_NAMES[lvl_num]}"
        execute_write(
            """
            UPDATE roadmap_milestones
            SET is_achieved = %s, achieved_at = %s
            WHERE roadmap_id = %s AND user_id = %s AND title = %s
            """,
            (all_done, now_utc if all_done else None, roadmap_id, user_id, lvl_title),
        )

    return get_roadmap_detail(user_id, roadmap_id)


def get_roadmap_progress(user_id: int, roadmap_id: int) -> dict[str, Any]:
    """Return calculated progress metrics for a single user-owned roadmap."""
    detail = get_roadmap_detail(user_id, roadmap_id)
    return {
        "roadmap_id": detail["id"],
        "title": detail["title"],
        "target_career": detail["target_career"],
        "progress": detail["progress"],
        "milestones": detail["milestones"],
    }


def add_or_update_milestone(user_id: int, roadmap_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Create a custom milestone or toggle achievement on an existing user-owned roadmap."""
    if not isinstance(data, dict):
        raise APIError("Request body must be a valid JSON object.", status_code=400, code="INVALID_PAYLOAD")

    plan = execute_query(
        "SELECT id, duration_weeks FROM roadmap_plans WHERE id = %s AND user_id = %s LIMIT 1",
        (roadmap_id, user_id),
        fetch_one=True,
    )
    if not plan:
        raise APIError("Roadmap not found.", status_code=404, code="ROADMAP_NOT_FOUND")

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    # Optional toggle of existing milestone_id
    milestone_id = data.get("milestone_id")
    if milestone_id is not None:
        try:
            mid = int(milestone_id)
        except (TypeError, ValueError) as exc:
            raise APIError("Invalid milestone_id.", status_code=400, code="VALIDATION_ERROR") from exc
        existing = execute_query(
            "SELECT id FROM roadmap_milestones WHERE id = %s AND roadmap_id = %s AND user_id = %s LIMIT 1",
            (mid, roadmap_id, user_id),
            fetch_one=True,
        )
        if not existing:
            raise APIError("Milestone not found.", status_code=404, code="MILESTONE_NOT_FOUND")
        achieved = bool(data.get("is_achieved", True))
        execute_write(
            "UPDATE roadmap_milestones SET is_achieved = %s, achieved_at = %s WHERE id = %s AND user_id = %s",
            (achieved, now_utc if achieved else None, mid, user_id),
        )
        return get_roadmap_detail(user_id, roadmap_id)

    title = (data.get("title") or "").strip()
    if not title or len(title) > 200:
        raise APIError("Milestone title must be between 1 and 200 characters.", status_code=400, code="VALIDATION_ERROR")

    try:
        target_week = int(data.get("target_week", 1))
    except (TypeError, ValueError) as exc:
        raise APIError("target_week must be an integer.", status_code=400, code="VALIDATION_ERROR") from exc
    if target_week < 1 or target_week > int(plan["duration_weeks"]):
        raise APIError(
            f"target_week must be between 1 and {plan['duration_weeks']}.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    description = (data.get("description") or "").strip() or None
    is_achieved = bool(data.get("is_achieved", False))

    execute_write(
        """
        INSERT INTO roadmap_milestones (roadmap_id, user_id, title, target_week, description, is_achieved, achieved_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (roadmap_id, user_id, title, target_week, description, is_achieved, now_utc if is_achieved else None),
    )
    return get_roadmap_detail(user_id, roadmap_id)


def get_roadmap_model_status() -> dict[str, Any]:
    """Return roadmap generator engine readiness and Gemini configuration status."""
    api_key = ""
    try:
        api_key = (current_app.config.get("GEMINI_API_KEY") or "").strip()
    except RuntimeError:
        api_key = (os.getenv("GEMINI_API_KEY") or "").strip()

    return {
        "engine_ready": True,
        "gemini_configured": bool(api_key),
        "fallback_mode": "deterministic_rule_based",
        "supported_careers": list(CAREER_LEVEL_TOPICS.keys()),
        "levels": list(LEVEL_NAMES.values()),
    }
