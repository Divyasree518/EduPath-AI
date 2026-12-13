"""AI-Powered Interview Preparation Assistant service layer."""

from datetime import datetime, timezone
import json
import logging
import os
import re
from typing import Any

from flask import current_app

from backend.services.gemini_service import get_gemini_model
from backend.services.interview_bank import (
    DIFFICULTY_LEVELS,
    HR_TOPICS,
    SKILL_TO_TECH_TOPIC,
    TECHNICAL_BANK,
    TECHNICAL_TOPICS,
    get_rule_based_hr_questions,
    get_rule_based_technical_questions,
)
from backend.services.skill_gap_service import collect_and_sync_student_skills
from backend.utils.auth_helpers import _parse_json_field
from backend.utils.responses import APIError
from database.db import execute_query, execute_write

logger = logging.getLogger(__name__)

INTERVIEW_MODES: dict[str, dict[str, str]] = {
    "technical": {
        "id": "technical",
        "label": "Technical Interview",
        "description": "Core programming, web frameworks, ML/AI, DSA, DBMS, OS & Computer Networks questions.",
    },
    "hr": {
        "id": "hr",
        "label": "HR & Behavioral Interview",
        "description": "Self-introduction, STAR behavioral scenarios, teamwork, leadership & project storytelling.",
    },
    "resume": {
        "id": "resume",
        "label": "Resume-Based Interview",
        "description": "Targeted questions grounded strictly in your uploaded resume's projects, skills & experience.",
    },
    "career": {
        "id": "career",
        "label": "Career-Based Interview",
        "description": "Role-specific questions tailored to your selected or recommended career path & skill gaps.",
    },
}

URL_PATTERN = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)
REASONING_CONNECTORS = (
    "because",
    "therefore",
    "however",
    "tradeoff",
    "trade-off",
    "for example",
    "such as",
    "instead",
    "whereas",
    "situation",
    "action",
    "result",
    "metric",
    "improve",
)


def _iso(val: Any) -> str | None:
    return val.isoformat() if hasattr(val, "isoformat") else (str(val) if val is not None else None)


def _strip_urls(text: str) -> str:
    return URL_PATTERN.sub("[reference omitted]", str(text or "")).strip()


def _get_gemini_api_key() -> str:
    try:
        return (current_app.config.get("GEMINI_API_KEY") or "").strip()
    except RuntimeError:
        return (os.getenv("GEMINI_API_KEY") or "").strip()


def get_interview_modes() -> dict[str, Any]:
    """Return supported interview modes, topics, difficulties, and MySQL career roles."""
    careers = execute_query("SELECT id, title, category FROM career_roles ORDER BY title ASC")
    return {
        "modes": list(INTERVIEW_MODES.values()),
        "technical_topics": list(TECHNICAL_TOPICS),
        "hr_topics": list(HR_TOPICS),
        "difficulties": list(DIFFICULTY_LEVELS),
        "min_questions": 1,
        "max_questions": 10,
        "careers": [
            {"id": int(r["id"]), "title": r["title"], "category": r["category"]}
            for r in careers
        ],
    }


def get_interview_model_status() -> dict[str, Any]:
    """Return Interview Preparation module readiness & Gemini configuration state."""
    api_key = _get_gemini_api_key()
    return {
        "engine_ready": True,
        "gemini_configured": bool(api_key),
        "question_generation_mode": "gemini_with_rule_fallback" if api_key else "curated_rule_based",
        "answer_evaluation_mode": "gemini_ai_with_rubric_fallback" if api_key else "deterministic_rubric_evaluator",
        "modes": list(INTERVIEW_MODES.keys()),
        "difficulties": list(DIFFICULTY_LEVELS),
        "technical_topics_count": len(TECHNICAL_TOPICS),
        "hr_topics_count": len(HR_TOPICS),
    }


def _gather_interview_context(
    user: dict[str, Any],
    interview_type: str,
    target_role_id=None,
    target_career: str | None = None,
    focus_topic: str | None = None,
) -> dict[str, Any]:
    """Gather authentic student skills, resume facts, career role, recommendations & weak areas."""
    user_id = int(user["id"])
    skill_profile = collect_and_sync_student_skills(user)
    existing_skills = [s["skill_name"] for s in skill_profile["skills"]]

    # Latest uploaded/analyzed resume
    latest_resume = execute_query(
        """
        SELECT id, file_name, extracted_text, detected_skills, ats_score, analysis_result, created_at
        FROM resumes
        WHERE user_id = %s
        ORDER BY created_at DESC, id DESC
        LIMIT 1
        """,
        (user_id,),
        fetch_one=True,
    )

    resume_facts: dict[str, Any] = {
        "has_resume": False,
        "file_name": None,
        "skills": [],
        "projects": [],
        "experience": [],
        "certifications": [],
        "education": [],
        "text_excerpt": "",
    }
    if latest_resume:
        analysis = _parse_json_field(latest_resume.get("analysis_result"), {})
        extracted = analysis.get("extracted", {}) if isinstance(analysis, dict) else {}
        detected_list = _parse_json_field(latest_resume.get("detected_skills"), [])
        res_skills = [
            s for s in (extracted.get("technical_skills") or detected_list or [])
            if isinstance(s, str) and s.strip()
        ]
        resume_facts = {
            "has_resume": True,
            "file_name": latest_resume.get("file_name"),
            "skills": res_skills[:12],
            "projects": [str(p).strip() for p in (extracted.get("projects") or []) if str(p).strip()][:5],
            "experience": [str(e).strip() for e in (extracted.get("experience") or []) if str(e).strip()][:5],
            "certifications": [str(c).strip() for c in (extracted.get("certifications") or []) if str(c).strip()][:5],
            "education": [str(ed).strip() for ed in (extracted.get("education") or []) if str(ed).strip()][:4],
            "text_excerpt": (latest_resume.get("extracted_text") or "")[:1800],
        }

    if interview_type == "resume" and not resume_facts["has_resume"]:
        raise APIError(
            "Please upload a resume in the Resume Analyzer before starting a Resume-Based interview.",
            status_code=400,
            code="RESUME_REQUIRED",
        )

    # Resolve target career role cleanly
    role_row = None
    if target_role_id not in (None, ""):
        try:
            rid = int(target_role_id)
        except (TypeError, ValueError) as exc:
            raise APIError("Invalid target_role_id.", status_code=400, code="VALIDATION_ERROR") from exc
        role_row = execute_query("SELECT * FROM career_roles WHERE id = %s LIMIT 1", (rid,), fetch_one=True)
        if not role_row:
            raise APIError("Selected career role was not found.", status_code=404, code="ROLE_NOT_FOUND")
    elif target_career and str(target_career).strip():
        role_row = execute_query(
            "SELECT * FROM career_roles WHERE LOWER(title) = LOWER(%s) LIMIT 1",
            (str(target_career).strip(),),
            fetch_one=True,
        )
        if not role_row:
            raise APIError(f"Career '{target_career}' was not found.", status_code=404, code="ROLE_NOT_FOUND")
    else:
        # Check saved top career recommendation from Career Recommendation Engine
        rec_row = execute_query(
            "SELECT details FROM predictions WHERE user_id = %s AND prediction_type = 'career_fit' ORDER BY created_at DESC, id ASC LIMIT 1",
            (user_id,),
            fetch_one=True,
        )
        if rec_row:
            details = _parse_json_field(rec_row.get("details"), {})
            rec_title = details.get("role_title") if isinstance(details, dict) else None
            if rec_title:
                role_row = execute_query(
                    "SELECT * FROM career_roles WHERE LOWER(title) = LOWER(%s) LIMIT 1",
                    (rec_title,),
                    fetch_one=True,
                )
        if not role_row and user.get("target_role_id"):
            role_row = execute_query(
                "SELECT * FROM career_roles WHERE id = %s LIMIT 1",
                (int(user["target_role_id"]),),
                fetch_one=True,
            )
        if not role_row:
            role_row = execute_query("SELECT * FROM career_roles ORDER BY id ASC LIMIT 1", fetch_one=True)

    role_id = int(role_row["id"]) if role_row else None
    role_title = role_row["title"] if role_row else "Software Engineer"
    role_desc = role_row.get("description", "") if role_row else ""

    required_skills: list[str] = []
    if role_id is not None:
        req_rows = execute_query(
            "SELECT skill_name FROM role_skills WHERE role_id = %s ORDER BY required_level DESC, id ASC",
            (role_id,),
        )
        required_skills = [r["skill_name"] for r in req_rows]

    # Latest Skill Gap missing skills + prior weak interview topics
    missing_skills: list[str] = []
    if role_id is not None:
        gap_row = execute_query(
            """
            SELECT missing_skills, partially_matched_skills
            FROM skill_gap_analyses
            WHERE user_id = %s AND role_id = %s
            ORDER BY analyzed_at DESC, id DESC
            LIMIT 1
            """,
            (user_id, role_id),
            fetch_one=True,
        )
        if gap_row:
            raw_missing = _parse_json_field(gap_row.get("missing_skills"), [])
            raw_partial = _parse_json_field(gap_row.get("partially_matched_skills"), [])
            missing_skills = [
                m["skill_name"] for m in [*raw_missing, *raw_partial] if isinstance(m, dict) and m.get("skill_name")
            ]

    if not missing_skills and required_skills:
        owned_lower = {s.lower() for s in existing_skills}
        missing_skills = [s for s in required_skills if s.lower() not in owned_lower]

    weak_iv_rows = execute_query(
        """
        SELECT q.topic, ROUND(AVG(e.score), 1) AS avg_score
        FROM interview_evaluations e
        JOIN interview_questions q ON e.question_id = q.id
        WHERE e.user_id = %s
        GROUP BY q.topic
        HAVING AVG(e.score) < 70
        ORDER BY avg_score ASC
        LIMIT 4
        """,
        (user_id,),
    )
    weak_interview_topics = [r["topic"] for r in weak_iv_rows]

    return {
        "user_id": user_id,
        "student_name": user.get("full_name") or "Student",
        "role_id": role_id,
        "role_title": role_title,
        "role_description": role_desc,
        "required_skills": required_skills,
        "existing_skills": existing_skills,
        "missing_skills": missing_skills,
        "weak_interview_topics": weak_interview_topics,
        "resume": resume_facts,
        "focus_topic": focus_topic,
    }


def _build_resume_rule_questions(ctx: dict[str, Any], difficulty: str, count: int) -> list[dict[str, Any]]:
    """Generate authentic Resume-Based interview questions without inventing absent resume items."""
    res = ctx["resume"]
    questions: list[dict[str, Any]] = []

    for idx, proj in enumerate(res["projects"], start=1):
        proj_snippet = proj[:140].rstrip(".,;:")
        questions.append(
            {
                "topic": f"Resume Project {idx}",
                "difficulty": difficulty,
                "interview_category": "Resume-Based Interview",
                "question_text": (
                    f"On your resume ({res['file_name']}), you listed the project: \"{proj_snippet}\". "
                    "Walk through the architecture, your specific engineering contribution, technical tradeoffs, and measurable outcome."
                ),
                "expected_concepts": ["architecture", "problem", "contribution", "tradeoff", "result"],
                "evaluation_criteria": [
                    "Clear description of problem & design",
                    "Specific personal technical ownership",
                    "Tradeoffs and concrete outcome/testing",
                ],
            }
        )

    for idx, exp in enumerate(res["experience"], start=1):
        exp_snippet = exp[:140].rstrip(".,;:")
        questions.append(
            {
                "topic": f"Resume Experience {idx}",
                "difficulty": difficulty,
                "interview_category": "Resume-Based Interview",
                "question_text": (
                    f"Regarding the experience item from your resume (\"{exp_snippet}\"), "
                    "what was the hardest technical challenge you solved and how did you verify correctness?"
                ),
                "expected_concepts": ["situation", "challenge", "debugging", "verification", "impact"],
                "evaluation_criteria": [
                    "Context and technical responsibility",
                    "Problem-solving methodology",
                    "Verification and measurable result",
                ],
            }
        )

    for cert in res["certifications"]:
        cert_snippet = cert[:120].rstrip(".,;:")
        questions.append(
            {
                "topic": "Resume Certifications",
                "difficulty": difficulty,
                "interview_category": "Resume-Based Interview",
                "question_text": (
                    f"Your resume references \"{cert_snippet}\". "
                    "How have you applied the core concepts from this certification inside a real codebase or dataset?"
                ),
                "expected_concepts": ["application", "concept", "implementation", "validation", "outcome"],
                "evaluation_criteria": [
                    "Practical application beyond theory",
                    "Concrete technical details",
                ],
            }
        )

    # Skill-grounded resume questions from detected resume skills
    for skill in res["skills"]:
        mapped = SKILL_TO_TECH_TOPIC.get(skill.lower())
        if mapped and mapped in TECHNICAL_BANK:
            bank_items = TECHNICAL_BANK[mapped].get(difficulty) or TECHNICAL_BANK[mapped]["intermediate"]
            base_q = dict(bank_items[0])
            questions.append(
                {
                    "topic": f"Resume Skill: {skill}",
                    "difficulty": difficulty,
                    "interview_category": "Resume-Based Interview",
                    "question_text": (
                        f"Your resume lists {skill} among your technical skills. {base_q['question_text']}"
                    ),
                    "expected_concepts": base_q["expected_concepts"],
                    "evaluation_criteria": base_q["evaluation_criteria"],
                }
            )
        else:
            questions.append(
                {
                    "topic": f"Resume Skill: {skill}",
                    "difficulty": difficulty,
                    "interview_category": "Resume-Based Interview",
                    "question_text": (
                        f"Your resume highlights proficiency in {skill}. Explain a concrete feature, pipeline, or bug fix where you used {skill} in production or a project."
                    ),
                    "expected_concepts": [skill.lower(), "design", "debugging", "performance", "testing"],
                    "evaluation_criteria": [
                        f"Accurate depth in {skill}",
                        "Concrete implementation details",
                        "Testing & edge-case handling",
                    ],
                }
            )

    if len(questions) < count:
        # Honest fallback questions grounded strictly in uploaded file/skills without inventing absent sections
        hr_extras = get_rule_based_hr_questions(count - len(questions), difficulty, focus_topic="Project explanation")
        for q in hr_extras:
            q["interview_category"] = "Resume-Based Interview"
            questions.append(q)

    return questions[:count]


def _build_career_rule_questions(ctx: dict[str, Any], difficulty: str, count: int) -> list[dict[str, Any]]:
    """Build Career-Based questions prioritized by role requirements, missing gaps & weak areas."""
    priority_topics = list(dict.fromkeys([*ctx["missing_skills"], *ctx["weak_interview_topics"], *ctx["required_skills"]]))
    questions: list[dict[str, Any]] = []

    tech_matches = get_rule_based_technical_questions(
        count=max(count, 4),
        difficulty=difficulty,
        focus_topic=ctx.get("focus_topic"),
        priority_topics=priority_topics,
    )
    for tq in tech_matches:
        tq_copy = dict(tq)
        tq_copy["interview_category"] = f"Career-Based ({ctx['role_title']})"
        questions.append(tq_copy)

    # Add role-alignment behavioral/architecture question grounded in career_roles
    if len(questions) >= 2:
        role_title = ctx["role_title"]
        core_req = ", ".join(ctx["required_skills"][:4]) or role_title
        career_q = {
            "topic": f"{role_title} Readiness",
            "difficulty": difficulty,
            "interview_category": f"Career-Based ({role_title})",
            "question_text": (
                f"As an aspiring {role_title} expected to work with {core_req}, "
                "describe how you would architect, test, and monitor a realistic end-to-end solution in this role."
            ),
            "expected_concepts": ["requirements", "architecture", "testing", "scalability", "monitoring"],
            "evaluation_criteria": [
                f"Alignment with {role_title} responsibilities",
                "Practical system design & testing strategy",
                "Awareness of reliability & edge cases",
            ],
        }
        questions = [career_q, *questions]

    return questions[:count]


def _build_rule_based_questions(
    ctx: dict[str, Any],
    interview_type: str,
    difficulty: str,
    count: int,
    focus_topic: str | None = None,
) -> list[dict[str, Any]]:
    if interview_type == "technical":
        priority = list(
            dict.fromkeys(
                [
                    *ctx.get("weak_interview_topics", []),
                    *ctx.get("existing_skills", []),
                    *ctx.get("required_skills", []),
                ]
            )
        )
        return get_rule_based_technical_questions(count, difficulty, focus_topic=focus_topic, priority_topics=priority)
    if interview_type == "hr":
        return get_rule_based_hr_questions(count, difficulty, focus_topic=focus_topic)
    if interview_type == "resume":
        return _build_resume_rule_questions(ctx, difficulty, count)
    return _build_career_rule_questions(ctx, difficulty, count)


def _validate_ai_questions_payload(
    parsed: Any,
    expected_count: int,
    interview_type: str,
    difficulty: str,
) -> list[dict[str, Any]] | None:
    """Strictly validate Gemini JSON question payload and strip any fabricated URLs."""
    raw_list = parsed.get("questions") if isinstance(parsed, dict) else parsed
    if not isinstance(raw_list, list) or not raw_list:
        return None

    validated: list[dict[str, Any]] = []
    default_cat = INTERVIEW_MODES[interview_type]["label"]

    for item in raw_list[:expected_count]:
        if not isinstance(item, dict):
            return None
        q_text = _strip_urls(item.get("question") or item.get("question_text") or "")
        topic = _strip_urls(item.get("topic") or "General")
        diff_raw = str(item.get("difficulty") or difficulty).strip().lower()
        diff = diff_raw if diff_raw in DIFFICULTY_LEVELS else difficulty
        category = _strip_urls(item.get("interview_category") or default_cat)

        raw_concepts = item.get("expected_concepts") or item.get("expected_answer_concepts") or []
        raw_criteria = item.get("evaluation_criteria") or []
        if isinstance(raw_criteria, str) and raw_criteria.strip():
            raw_criteria = [raw_criteria.strip()]

        concepts = [_strip_urls(c) for c in raw_concepts if str(c).strip()] if isinstance(raw_concepts, list) else []
        criteria = [_strip_urls(c) for c in raw_criteria if str(c).strip()] if isinstance(raw_criteria, list) else []

        if len(q_text) < 12 or not topic or len(concepts) < 2 or not criteria:
            return None

        validated.append(
            {
                "topic": topic[:120],
                "difficulty": diff,
                "interview_category": category[:80],
                "question_text": q_text,
                "expected_concepts": concepts[:7],
                "evaluation_criteria": criteria[:5],
            }
        )

    return validated if len(validated) == expected_count else None


def _generate_questions_with_gemini_or_fallback(
    ctx: dict[str, Any],
    interview_type: str,
    difficulty: str,
    count: int,
    focus_topic: str | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """Generate interview questions via Gemini API when configured, or fall back cleanly."""
    rule_questions = _build_rule_based_questions(ctx, interview_type, difficulty, count, focus_topic)
    api_key = _get_gemini_api_key()
    if not api_key:
        return rule_questions, "rule_based"

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        resume_context = (
            f"Resume File: {ctx['resume']['file_name']}\n"
            f"Projects: {ctx['resume']['projects']}\n"
            f"Skills: {ctx['resume']['skills']}\n"
            f"Experience: {ctx['resume']['experience']}\n"
            f"Certifications: {ctx['resume']['certifications']}\n"
            f"Excerpt: {ctx['resume']['text_excerpt'][:1000]}"
            if interview_type == "resume"
            else f"Student Verified Skills: {ctx['existing_skills'][:12]}"
        )

        prompt = f"""
You are a senior technical & behavioral interviewer preparing a realistic practice session.
CRITICAL GROUNDING RULES:
- Never invent resume projects, internships, certifications, or skills the student does not have.
- Never include URLs or external links.
- Generate EXACTLY {count} distinct interview question(s).

Interview Mode: {INTERVIEW_MODES[interview_type]['label']} ({interview_type})
Difficulty: {difficulty}
Focus Topic: {focus_topic or 'Balanced mix'}
Target Career: {ctx['role_title']}
Missing / Priority Skills: {ctx['missing_skills'][:8]}
{resume_context}

Allowed technical topics if technical mode: {[focus_topic] if focus_topic and interview_type == 'technical' else list(TECHNICAL_TOPICS)}
Allowed HR topics if HR mode: {[focus_topic] if focus_topic and interview_type == 'hr' else list(HR_TOPICS)}
If Focus Topic is specified (not 'Balanced mix'), EVERY question MUST be strictly on '{focus_topic}' and use "topic": "{focus_topic}".

Return ONLY valid JSON:
{{
  "questions": [
    {{
      "question": "Clear interview question text",
      "topic": "Short topic label",
      "difficulty": "{difficulty}",
      "interview_category": "{INTERVIEW_MODES[interview_type]['label']}",
      "expected_concepts": ["3 to 6 concise key concepts expected in an ideal answer"],
      "evaluation_criteria": ["2 to 4 concise rubric criteria"]
    }}
  ]
}}
""".strip()

        response = client.models.generate_content(
            model=get_gemini_model(),
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.35),
        )
        parsed = json.loads((response.text or "").strip())
        validated = _validate_ai_questions_payload(parsed, count, interview_type, difficulty)
        if validated:
            return validated, "gemini"
        logger.warning("Gemini interview questions failed JSON schema validation; using rule-based bank.")
    except Exception as exc:
        logger.warning("Gemini question generation failed; using rule-based fallback: %s", exc)

    return rule_questions, "rule_based"


def _evaluate_answer_rule_based(
    question: dict[str, Any],
    answer_text: str,
) -> dict[str, Any]:
    """Transparent deterministic rubric evaluation when Gemini AI is unavailable."""
    lower = answer_text.lower()
    words = re.findall(r"\b\w+\b", answer_text)
    word_count = len(words)
    sentences = [s.strip() for s in re.split(r"[.!?]+", answer_text) if len(s.strip()) >= 4]

    expected: list[str] = question["expected_concepts"] or []
    covered: list[str] = []
    missing: list[str] = []

    for concept in expected:
        tokens = [t for t in re.findall(r"[a-z0-9\+\#]+", concept.lower()) if len(t) >= 2]
        if not tokens:
            continue
        matched_tokens = sum(1 for tok in tokens if tok in lower)
        if concept.lower() in lower or matched_tokens >= max(1, (len(tokens) + 1) // 2):
            covered.append(concept)
        else:
            missing.append(concept)

    concept_ratio = (len(covered) / len(expected)) if expected else 0.5
    concept_understanding = round(min(100.0, 20.0 + concept_ratio * 80.0), 1)

    # Relevance from topic + question tokens appearing in answer
    q_tokens = {
        tok for tok in re.findall(r"[a-z0-9]{4,}", f"{question['topic']} {question['question_text']}".lower())
        if tok not in {"what", "when", "where", "which", "explain", "describe", "compare", "difference", "between", "your", "would", "with", "that", "this", "from", "have"}
    }
    ans_token_set = set(re.findall(r"[a-z0-9]{4,}", lower))
    topic_overlap = len(q_tokens & ans_token_set)
    relevance = round(min(100.0, 35.0 + min(4, topic_overlap) * 10.0 + concept_ratio * 25.0), 1)

    target_words = {"beginner": 45, "intermediate": 65, "advanced": 85}.get(question["difficulty"], 60)
    length_ratio = min(1.0, word_count / target_words)
    completeness = round(min(100.0, 15.0 + length_ratio * 45.0 + concept_ratio * 40.0), 1)

    connector_hits = sum(1 for c in REASONING_CONNECTORS if c in lower)
    has_numbers = bool(re.search(r"\d", answer_text))
    sentence_bonus = min(3, len(sentences)) * 12.0
    clarity = round(min(100.0, 30.0 + sentence_bonus + min(3, connector_hits) * 9.0 + (8.0 if has_numbers else 0.0)), 1)
    communication_quality = round(min(100.0, (clarity * 0.65) + (length_ratio * 35.0)), 1)
    technical_correctness = round(min(100.0, (concept_understanding * 0.70) + (relevance * 0.30)), 1)

    overall_score = round(
        (technical_correctness * 0.25)
        + (concept_understanding * 0.25)
        + (relevance * 0.15)
        + (completeness * 0.15)
        + (clarity * 0.10)
        + (communication_quality * 0.10),
        1,
    )

    strengths: list[str] = []
    if covered:
        strengths.append(f"Addressed {len(covered)}/{len(expected)} expected concepts: {', '.join(covered[:4])}.")
    if word_count >= target_words * 0.8:
        strengths.append(f"Provided substantive detail ({word_count} words across {max(1, len(sentences))} sentence(s)).")
    if connector_hits >= 1 or has_numbers:
        strengths.append("Used structured reasoning or concrete specifics to support points.")
    if not strengths:
        strengths.append("Submitted a concise direct response aligned with the prompt topic.")

    weaknesses: list[str] = []
    if missing:
        weaknesses.append(f"Did not cover key concepts: {', '.join(missing[:4])}.")
    if word_count < target_words * 0.65:
        weaknesses.append(
            f"Response depth ({word_count} words) is brief for {question['difficulty']} level; aim for ~{target_words}+ words."
        )
    if len(sentences) < 2:
        weaknesses.append("Break explanation into clear multi-sentence points covering definition, tradeoffs, and example.")

    explanation = (
        f"A strong {question['difficulty']} answer on '{question['topic']}' should clearly integrate: "
        f"{', '.join(expected)}. Rubric focus: {'; '.join(question['evaluation_criteria'][:3])}."
    )

    suggestions: list[str] = []
    if missing:
        suggestions.append(f"Explicitly define and connect missing concept(s): {', '.join(missing[:3])}.")
    suggestions.append("Include one concrete implementation example or quantified result/tradeoff to raise completeness.")
    if len(sentences) < 3:
        suggestions.append("Structure answers as: (1) core principle, (2) practical mechanism/tradeoff, (3) real example.")

    return {
        "score": overall_score,
        "rubric_scores": {
            "technical_correctness": technical_correctness,
            "concept_understanding": concept_understanding,
            "relevance": relevance,
            "completeness": completeness,
            "clarity": clarity,
            "communication_quality": communication_quality,
        },
        "covered_concepts": covered,
        "missing_concepts": missing,
        "strengths": strengths,
        "weaknesses": weaknesses if weaknesses else ["Solid coverage across expected rubric dimensions."],
        "correct_answer_explanation": explanation,
        "improvement_suggestions": suggestions,
        "evaluation_source": "rule_based_fallback",
        "is_ai_evaluated": False,
        "evaluation_disclaimer": (
            "Deterministic rule-based rubric evaluation (Gemini AI unavailable); reflects concept coverage "
            "and response structure rather than an AI or official exam grade."
        ),
    }


def _validate_ai_evaluation_payload(parsed: Any, expected_concepts: list[str]) -> dict[str, Any] | None:
    """Strictly validate Gemini answer evaluation JSON structure."""
    if not isinstance(parsed, dict):
        return None
    try:
        score = float(parsed.get("score"))
    except (TypeError, ValueError):
        return None
    if score < 0 or score > 100:
        return None

    rubric = parsed.get("rubric_scores")
    required_dims = (
        "technical_correctness",
        "concept_understanding",
        "relevance",
        "completeness",
        "clarity",
        "communication_quality",
    )
    if not isinstance(rubric, dict):
        return None
    clean_rubric: dict[str, float] = {}
    for dim in required_dims:
        try:
            val = float(rubric.get(dim))
        except (TypeError, ValueError):
            return None
        if val < 0 or val > 100:
            return None
        clean_rubric[dim] = round(val, 1)

    strengths = [_strip_urls(s) for s in (parsed.get("strengths") or []) if str(s).strip()]
    weaknesses = [_strip_urls(w) for w in (parsed.get("weaknesses") or []) if str(w).strip()]
    missing = [_strip_urls(m) for m in (parsed.get("missing_concepts") or []) if str(m).strip()]
    covered = [_strip_urls(c) for c in (parsed.get("covered_concepts") or []) if str(c).strip()]
    explanation = _strip_urls(parsed.get("correct_answer_explanation") or "")
    suggestions = [_strip_urls(s) for s in (parsed.get("improvement_suggestions") or []) if str(s).strip()]

    if not explanation or not strengths or not suggestions:
        return None

    return {
        "score": round(score, 1),
        "rubric_scores": clean_rubric,
        "covered_concepts": covered[:8],
        "missing_concepts": missing[:8],
        "strengths": strengths[:5],
        "weaknesses": weaknesses[:5],
        "correct_answer_explanation": explanation,
        "improvement_suggestions": suggestions[:5],
        "evaluation_source": "gemini_ai",
        "is_ai_evaluated": True,
        "evaluation_disclaimer": (
            "AI-generated qualitative assessment via Gemini (advisory practice feedback, not an official graded exam)."
        ),
    }


def _evaluate_answer_with_gemini_or_fallback(question: dict[str, Any], answer_text: str) -> dict[str, Any]:
    """Evaluate student answer via Gemini JSON when configured, or transparent rule-based fallback."""
    api_key = _get_gemini_api_key()
    if not api_key:
        return _evaluate_answer_rule_based(question, answer_text)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = f"""
You are a senior interview evaluator. Evaluate the student's written response fairly and objectively.
Never invent things the student did not write. Do not include URLs.

Category: {question['interview_category']}
Topic: {question['topic']}
Difficulty: {question['difficulty']}
Question: {question['question_text']}
Expected Concepts: {question['expected_concepts']}
Evaluation Criteria: {question['evaluation_criteria']}

Student Answer:
\"\"\"{answer_text[:3000]}\"\"\"

Score each dimension from 0 to 100 and return ONLY valid JSON:
{{
  "score": 78,
  "rubric_scores": {{
    "technical_correctness": 80,
    "concept_understanding": 75,
    "relevance": 85,
    "completeness": 70,
    "clarity": 80,
    "communication_quality": 78
  }},
  "covered_concepts": ["concepts accurately present in the answer"],
  "missing_concepts": ["expected concepts omitted or inaccurate"],
  "strengths": ["2 to 3 concise strengths observed"],
  "weaknesses": ["1 to 3 concise gaps observed"],
  "correct_answer_explanation": "Clear concise model explanation covering all expected concepts",
  "improvement_suggestions": ["2 to 3 actionable improvements"]
}}
""".strip()

        resp = client.models.generate_content(
            model=get_gemini_model(),
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
        )
        parsed = json.loads((resp.text or "").strip())
        validated = _validate_ai_evaluation_payload(parsed, question["expected_concepts"])
        if validated:
            return validated
        logger.warning("Gemini answer evaluation failed schema validation; using fallback evaluator.")
    except Exception as exc:
        logger.warning("Gemini answer evaluation failed; using fallback evaluator: %s", exc)

    return _evaluate_answer_rule_based(question, answer_text)


def start_interview_session(user: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """Validate configuration, generate questions, persist session in MySQL, and return session details."""
    if not isinstance(payload, dict):
        raise APIError("Request body must be a valid JSON object.", status_code=400, code="INVALID_PAYLOAD")

    interview_type = str(payload.get("interview_type") or payload.get("mode") or "technical").strip().lower()
    if interview_type not in INTERVIEW_MODES:
        raise APIError(
            f"interview_type must be one of: {', '.join(INTERVIEW_MODES.keys())}.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    difficulty = str(payload.get("difficulty") or "intermediate").strip().lower()
    if difficulty not in DIFFICULTY_LEVELS:
        raise APIError(
            f"difficulty must be one of: {', '.join(DIFFICULTY_LEVELS)}.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    try:
        question_count = int(payload.get("question_count", 5))
    except (TypeError, ValueError) as exc:
        raise APIError("question_count must be an integer between 1 and 10.", status_code=400, code="VALIDATION_ERROR") from exc
    if question_count < 1 or question_count > 10:
        raise APIError("question_count must be between 1 and 10.", status_code=400, code="VALIDATION_ERROR")

    focus_topic = (payload.get("focus_topic") or payload.get("topic") or "").strip() or None
    if focus_topic:
        if interview_type == "technical" and focus_topic not in TECHNICAL_BANK:
            raise APIError(
                f"Unsupported technical topic '{focus_topic}'.",
                status_code=400,
                code="VALIDATION_ERROR",
            )
        if interview_type == "hr" and focus_topic not in HR_TOPICS:
            raise APIError(
                f"Unsupported HR topic '{focus_topic}'.",
                status_code=400,
                code="VALIDATION_ERROR",
            )

    ctx = _gather_interview_context(
        user=user,
        interview_type=interview_type,
        target_role_id=payload.get("target_role_id"),
        target_career=payload.get("target_career"),
        focus_topic=focus_topic,
    )

    questions, source = _generate_questions_with_gemini_or_fallback(
        ctx=ctx,
        interview_type=interview_type,
        difficulty=difficulty,
        count=question_count,
        focus_topic=focus_topic,
    )

    user_id = int(user["id"])
    sess_res = execute_write(
        """
        INSERT INTO interview_sessions (
            user_id, role_id, interview_type, target_career, focus_topic,
            difficulty, question_count, generation_source, status
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'in_progress')
        """,
        (
            user_id,
            ctx["role_id"],
            interview_type,
            ctx["role_title"],
            focus_topic,
            difficulty,
            len(questions),
            source,
        ),
    )
    session_id = int(sess_res["lastrowid"])

    for idx, q in enumerate(questions, start=1):
        execute_write(
            """
            INSERT INTO interview_questions (
                session_id, user_id, question_index, topic, difficulty,
                interview_category, question_text, expected_concepts,
                evaluation_criteria, generation_source
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session_id,
                user_id,
                idx,
                q["topic"][:120],
                q["difficulty"],
                q["interview_category"][:80],
                q["question_text"],
                json.dumps(q["expected_concepts"]),
                json.dumps(q["evaluation_criteria"]),
                source,
            ),
        )

    return get_interview_session(user_id, session_id)


def _format_session_detail(sess: dict[str, Any], q_rows: list[dict[str, Any]], ans_rows: list[dict[str, Any]], eval_rows: list[dict[str, Any]]) -> dict[str, Any]:
    ans_by_qid = {int(a["question_id"]): a for a in ans_rows}
    eval_by_qid = {int(e["question_id"]): e for e in eval_rows}

    questions = []
    answered_count = 0
    for q in q_rows:
        qid = int(q["id"])
        ans = ans_by_qid.get(qid)
        ev = eval_by_qid.get(qid)
        if ans and ev:
            answered_count += 1
        questions.append(
            {
                "id": qid,
                "question_index": int(q["question_index"]),
                "topic": q["topic"],
                "difficulty": q["difficulty"],
                "interview_category": q["interview_category"],
                "question_text": q["question_text"],
                "expected_concepts": _parse_json_field(q.get("expected_concepts"), []),
                "evaluation_criteria": _parse_json_field(q.get("evaluation_criteria"), []),
                "generation_source": q["generation_source"],
                "answer": {
                    "id": int(ans["id"]),
                    "answer_text": ans["answer_text"],
                    "word_count": int(ans["word_count"]),
                    "submitted_at": _iso(ans.get("submitted_at")),
                } if ans else None,
                "evaluation": {
                    "score": float(ev["score"]),
                    "rubric_scores": _parse_json_field(ev.get("rubric_scores"), {}),
                    "covered_concepts": _parse_json_field(ev.get("covered_concepts"), []),
                    "missing_concepts": _parse_json_field(ev.get("missing_concepts"), []),
                    "strengths": _parse_json_field(ev.get("strengths"), []),
                    "weaknesses": _parse_json_field(ev.get("weaknesses"), []),
                    "correct_answer_explanation": ev["correct_answer_explanation"],
                    "improvement_suggestions": _parse_json_field(ev.get("improvement_suggestions"), []),
                    "evaluation_source": ev["evaluation_source"],
                    "is_ai_evaluated": bool(ev["is_ai_evaluated"]),
                    "evaluation_disclaimer": (
                        "AI-generated qualitative assessment via Gemini (advisory practice feedback, not an official graded exam)."
                        if ev["is_ai_evaluated"]
                        else "Deterministic rule-based rubric evaluation (Gemini AI unavailable); reflects concept coverage and response structure rather than an AI or official exam grade."
                    ),
                    "evaluated_at": _iso(ev.get("evaluated_at")),
                } if ev else None,
            }
        )

    total_q = len(questions)
    feedback_summary = _parse_json_field(sess.get("feedback_summary"), None)

    return {
        "id": int(sess["id"]),
        "user_id": int(sess["user_id"]),
        "role_id": int(sess["role_id"]) if sess.get("role_id") is not None else None,
        "interview_type": sess["interview_type"],
        "mode_label": INTERVIEW_MODES.get(sess["interview_type"], {}).get("label", sess["interview_type"]),
        "target_career": sess.get("target_career"),
        "focus_topic": sess.get("focus_topic"),
        "difficulty": sess["difficulty"],
        "question_count": total_q,
        "answered_count": answered_count,
        "all_answered": answered_count >= total_q and total_q > 0,
        "generation_source": sess["generation_source"],
        "status": sess["status"],
        "overall_score": float(sess["overall_score"]) if sess.get("overall_score") is not None else None,
        "evaluation_source": sess.get("evaluation_source"),
        "feedback": feedback_summary,
        "started_at": _iso(sess.get("started_at")),
        "completed_at": _iso(sess.get("completed_at")),
        "created_at": _iso(sess.get("created_at")),
        "questions": questions,
    }


def get_interview_session(user_id: int, session_id: int) -> dict[str, Any]:
    """Return a single interview session owned strictly by the authenticated user."""
    sess = execute_query(
        "SELECT * FROM interview_sessions WHERE id = %s AND user_id = %s LIMIT 1",
        (session_id, user_id),
        fetch_one=True,
    )
    if not sess:
        raise APIError("Interview session not found.", status_code=404, code="SESSION_NOT_FOUND")

    q_rows = execute_query(
        "SELECT * FROM interview_questions WHERE session_id = %s AND user_id = %s ORDER BY question_index ASC",
        (session_id, user_id),
    )
    ans_rows = execute_query(
        "SELECT * FROM interview_answers WHERE session_id = %s AND user_id = %s",
        (session_id, user_id),
    )
    eval_rows = execute_query(
        "SELECT * FROM interview_evaluations WHERE session_id = %s AND user_id = %s",
        (session_id, user_id),
    )
    return _format_session_detail(sess, q_rows, ans_rows, eval_rows)


def submit_interview_answer(user_id: int, session_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Validate, persist, and evaluate a student's answer for a question inside their session."""
    if not isinstance(payload, dict):
        raise APIError("Request body must be a valid JSON object.", status_code=400, code="INVALID_PAYLOAD")

    sess = execute_query(
        "SELECT id, status FROM interview_sessions WHERE id = %s AND user_id = %s LIMIT 1",
        (session_id, user_id),
        fetch_one=True,
    )
    if not sess:
        raise APIError("Interview session not found.", status_code=404, code="SESSION_NOT_FOUND")
    if sess["status"] == "completed":
        raise APIError("Completed interview sessions cannot be modified.", status_code=400, code="SESSION_COMPLETED")

    try:
        question_id = int(payload.get("question_id"))
    except (TypeError, ValueError) as exc:
        raise APIError("Valid question_id is required.", status_code=400, code="VALIDATION_ERROR") from exc

    q_row = execute_query(
        "SELECT * FROM interview_questions WHERE id = %s AND session_id = %s AND user_id = %s LIMIT 1",
        (question_id, session_id, user_id),
        fetch_one=True,
    )
    if not q_row:
        raise APIError("Question not found in this interview session.", status_code=404, code="QUESTION_NOT_FOUND")

    answer_text = str(payload.get("answer_text") if payload.get("answer_text") is not None else (payload.get("answer") or "")).strip()
    words = re.findall(r"\b\w+\b", answer_text)
    if len(answer_text) < 10 or len(words) < 3:
        raise APIError(
            "Please provide a meaningful answer (at least 10 characters and 3 words).",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    question_obj = {
        "id": int(q_row["id"]),
        "topic": q_row["topic"],
        "difficulty": q_row["difficulty"],
        "interview_category": q_row["interview_category"],
        "question_text": q_row["question_text"],
        "expected_concepts": _parse_json_field(q_row.get("expected_concepts"), []),
        "evaluation_criteria": _parse_json_field(q_row.get("evaluation_criteria"), []),
    }

    evaluation = _evaluate_answer_with_gemini_or_fallback(question_obj, answer_text)
    word_count = len(words)

    existing_ans = execute_query(
        "SELECT id FROM interview_answers WHERE question_id = %s AND user_id = %s LIMIT 1",
        (question_id, user_id),
        fetch_one=True,
    )
    if existing_ans:
        answer_id = int(existing_ans["id"])
        execute_write(
            "UPDATE interview_answers SET answer_text = %s, word_count = %s WHERE id = %s AND user_id = %s",
            (answer_text, word_count, answer_id, user_id),
        )
        execute_write(
            """
            UPDATE interview_evaluations
            SET score = %s, rubric_scores = %s, strengths = %s, weaknesses = %s,
                covered_concepts = %s, missing_concepts = %s, correct_answer_explanation = %s,
                improvement_suggestions = %s, evaluation_source = %s, is_ai_evaluated = %s,
                evaluated_at = CURRENT_TIMESTAMP
            WHERE question_id = %s AND user_id = %s
            """,
            (
                evaluation["score"],
                json.dumps(evaluation["rubric_scores"]),
                json.dumps(evaluation["strengths"]),
                json.dumps(evaluation["weaknesses"]),
                json.dumps(evaluation["covered_concepts"]),
                json.dumps(evaluation["missing_concepts"]),
                evaluation["correct_answer_explanation"],
                json.dumps(evaluation["improvement_suggestions"]),
                evaluation["evaluation_source"],
                evaluation["is_ai_evaluated"],
                question_id,
                user_id,
            ),
        )
    else:
        ans_res = execute_write(
            """
            INSERT INTO interview_answers (session_id, question_id, user_id, answer_text, word_count)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (session_id, question_id, user_id, answer_text, word_count),
        )
        answer_id = int(ans_res["lastrowid"])
        execute_write(
            """
            INSERT INTO interview_evaluations (
                session_id, question_id, answer_id, user_id, score, rubric_scores,
                strengths, weaknesses, covered_concepts, missing_concepts,
                correct_answer_explanation, improvement_suggestions,
                evaluation_source, is_ai_evaluated
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session_id,
                question_id,
                answer_id,
                user_id,
                evaluation["score"],
                json.dumps(evaluation["rubric_scores"]),
                json.dumps(evaluation["strengths"]),
                json.dumps(evaluation["weaknesses"]),
                json.dumps(evaluation["covered_concepts"]),
                json.dumps(evaluation["missing_concepts"]),
                evaluation["correct_answer_explanation"],
                json.dumps(evaluation["improvement_suggestions"]),
                evaluation["evaluation_source"],
                evaluation["is_ai_evaluated"],
            ),
        )

    session_state = get_interview_session(user_id, session_id)
    updated_q = next(q for q in session_state["questions"] if q["id"] == question_id)
    return {
        "session_id": session_id,
        "question_id": question_id,
        "answered_count": session_state["answered_count"],
        "question_count": session_state["question_count"],
        "all_answered": session_state["all_answered"],
        "question": updated_q,
    }


def _build_session_feedback(session: dict[str, Any]) -> dict[str, Any]:
    """Aggregate real per-question scores into topic performance, strengths/weaknesses & revision targets."""
    questions = session["questions"]
    evaluated_items = [q for q in questions if q.get("evaluation") is not None]
    if not evaluated_items:
        raise APIError(
            "Submit at least one answer before completing the interview session.",
            status_code=400,
            code="NO_ANSWERS_SUBMITTED",
        )

    scores = [float(q["evaluation"]["score"]) for q in evaluated_items]
    overall_score = round(sum(scores) / len(scores), 1)

    # Performance grouped by topic
    topic_buckets: dict[str, list[float]] = {}
    missing_pool: list[str] = []
    ai_count = 0
    fallback_count = 0

    for q in evaluated_items:
        ev = q["evaluation"]
        topic_buckets.setdefault(q["topic"], []).append(float(ev["score"]))
        missing_pool.extend(ev.get("missing_concepts") or [])
        if ev.get("is_ai_evaluated"):
            ai_count += 1
        else:
            fallback_count += 1

    performance_by_topic = []
    strong_areas = []
    weak_areas = []
    for topic, t_scores in topic_buckets.items():
        avg = round(sum(t_scores) / len(t_scores), 1)
        entry = {"topic": topic, "average_score": avg, "questions_answered": len(t_scores)}
        performance_by_topic.append(entry)
        if avg >= 70.0:
            strong_areas.append(topic)
        else:
            weak_areas.append(topic)

    performance_by_topic.sort(key=lambda x: x["average_score"], reverse=True)

    # Deduplicated missing concepts & weak topics for Learning Roadmap revision linkage
    suggested_topics = list(dict.fromkeys([*weak_areas, *missing_pool[:6]]))

    if ai_count > 0 and fallback_count == 0:
        eval_source = "gemini_ai"
        eval_note = "Evaluated via Gemini AI (advisory qualitative assessment, not an official graded exam)."
    elif ai_count > 0 and fallback_count > 0:
        eval_source = "mixed_ai_and_fallback"
        eval_note = f"{ai_count} answer(s) evaluated via Gemini AI and {fallback_count} via deterministic rubric fallback."
    else:
        eval_source = "rule_based_fallback"
        eval_note = (
            "Evaluated using the deterministic rule-based rubric (Gemini AI unavailable); reflects concept coverage "
            "and response structure rather than an AI assessment."
        )

    recommendations = []
    if weak_areas:
        recommendations.append(
            f"Prioritize targeted revision on weak topic(s): {', '.join(weak_areas[:4])} in your Personalized Learning Roadmap."
        )
    if missing_pool:
        uniq_missing = list(dict.fromkeys(missing_pool))[:5]
        recommendations.append(f"Practice weaving concrete explanations for: {', '.join(uniq_missing)}.")
    if strong_areas:
        recommendations.append(
            f"Maintain momentum in strong areas ({', '.join(strong_areas[:3])}) and practice timed intermediate/advanced rounds."
        )
    if len(evaluated_items) < session["question_count"]:
        unanswered = session["question_count"] - len(evaluated_items)
        recommendations.append(f"You completed {len(evaluated_items)} of {session['question_count']} questions ({unanswered} skipped).")
    if not recommendations:
        recommendations.append("Advance to the next difficulty tier and add quantified architecture examples.")

    return {
        "session_id": session["id"],
        "overall_score": overall_score,
        "answered_count": len(evaluated_items),
        "total_questions": session["question_count"],
        "performance_by_topic": performance_by_topic,
        "strong_areas": strong_areas,
        "weak_areas": weak_areas,
        "suggested_topics_to_revise": suggested_topics[:8],
        "personalized_recommendations": recommendations,
        "evaluation_source": eval_source,
        "is_ai_evaluated": ai_count > 0 and fallback_count == 0,
        "evaluation_note": eval_note,
    }


def complete_interview_session(user_id: int, session_id: int) -> dict[str, Any]:
    """Finalize an interview session, calculate real overall score, and persist feedback summary."""
    session = get_interview_session(user_id, session_id)
    feedback = _build_session_feedback(session)
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    execute_write(
        """
        UPDATE interview_sessions
        SET status = 'completed', overall_score = %s, evaluation_source = %s,
            feedback_summary = %s, completed_at = %s
        WHERE id = %s AND user_id = %s
        """,
        (
            feedback["overall_score"],
            feedback["evaluation_source"],
            json.dumps(feedback),
            now_utc,
            session_id,
            user_id,
        ),
    )

    updated = get_interview_session(user_id, session_id)
    return {
        "session": updated,
        "feedback": feedback,
    }


def get_interview_feedback(user_id: int, session_id: int) -> dict[str, Any]:
    """Return stored final feedback & question breakdown for a completed user-owned session."""
    session = get_interview_session(user_id, session_id)
    if session["status"] != "completed":
        raise APIError(
            "Complete the interview session first before viewing final feedback.",
            status_code=400,
            code="SESSION_NOT_COMPLETED",
        )
    feedback = session.get("feedback") or _build_session_feedback(session)
    return {
        "session": session,
        "feedback": feedback,
    }


def get_interview_history(user_id: int) -> list[dict[str, Any]]:
    """Return all interview practice sessions owned strictly by the authenticated user."""
    rows = execute_query(
        """
        SELECT
            s.*,
            (SELECT COUNT(*) FROM interview_answers a WHERE a.session_id = s.id AND a.user_id = s.user_id) AS answered_count
        FROM interview_sessions s
        WHERE s.user_id = %s
        ORDER BY s.created_at DESC, s.id DESC
        """,
        (user_id,),
    )
    return [
        {
            "id": int(r["id"]),
            "interview_type": r["interview_type"],
            "mode_label": INTERVIEW_MODES.get(r["interview_type"], {}).get("label", r["interview_type"]),
            "target_career": r.get("target_career"),
            "focus_topic": r.get("focus_topic"),
            "difficulty": r["difficulty"],
            "question_count": int(r["question_count"]),
            "answered_count": int(r.get("answered_count") or 0),
            "generation_source": r["generation_source"],
            "status": r["status"],
            "overall_score": float(r["overall_score"]) if r.get("overall_score") is not None else None,
            "evaluation_source": r.get("evaluation_source"),
            "started_at": _iso(r.get("started_at")),
            "completed_at": _iso(r.get("completed_at")),
            "created_at": _iso(r.get("created_at")),
        }
        for r in rows
    ]
