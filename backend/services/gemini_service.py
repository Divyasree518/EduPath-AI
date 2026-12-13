"""Gemini API integration with honest rule-based fallback when unconfigured or unavailable."""

import json
import logging
import os
from typing import Any

from flask import current_app

from backend.config import BaseConfig

logger = logging.getLogger(__name__)


def get_gemini_model() -> str:
    """Return the centralized configured Gemini model name."""
    try:
        configured = (current_app.config.get("GEMINI_MODEL") or "").strip()
    except RuntimeError:
        configured = (os.getenv("GEMINI_MODEL") or "").strip()
    return configured or BaseConfig.DEFAULT_GEMINI_MODEL


def _build_rule_based_feedback(
    extracted: dict[str, Any],
    scoring: dict[str, Any],
    target_role_title: str,
) -> dict[str, Any]:
    """Generate transparent rule-based feedback directly from extracted resume evidence."""
    missing_skills = scoring.get("missing_target_skills", [])
    missing_sections = scoring.get("missing_sections", [])
    projects = extracted.get("projects", [])
    skills_found = extracted.get("technical_skills", [])

    personalized = list(scoring.get("recommendations", []))
    if not personalized:
        personalized.append(
            f"Your resume covers key fundamentals for {target_role_title}; tailor bullet points to mirror job description phrasing."
        )

    missing_skill_recs = (
        [f"Learn and add a project demonstrating {skill} for {target_role_title}." for skill in missing_skills[:5]]
        if missing_skills
        else [f"All core target skills for {target_role_title} were detected in your resume."]
    )

    if projects:
        project_improvements = [
            "Follow the Action + Tech Stack + Quantified Metric pattern (e.g., 'Built a Flask + Scikit-learn pipeline achieving 89% F1 across 4,000 samples').",
            f"Highlight deployment or testing details alongside your {len(projects)} extracted project entry/entries.",
        ]
    else:
        project_improvements = [
            "Add a dedicated 'Projects' section with 2–3 technical projects listing architecture, tools used, and measurable results."
        ]

    summary_improvement = (
        f"Open with a 2-line Professional Summary targeting {target_role_title}, highlighting "
        f"{', '.join(skills_found[:4]) if skills_found else 'your primary technical stack'} and measurable project outcomes."
    )

    ats_recommendations = [
        "Use standard single-column headings (Education, Skills, Projects, Experience, Certifications) so ATS parsers extract every section.",
        "Avoid embedding text inside images or complex multi-column tables.",
    ]
    if missing_sections:
        ats_recommendations.append(f"Include missing section(s): {', '.join(missing_sections)}.")

    return {
        "source": "rule_based",
        "gemini_used": False,
        "personalized_suggestions": personalized,
        "missing_skill_recommendations": missing_skill_recs,
        "project_description_improvements": project_improvements,
        "professional_summary_improvement": summary_improvement,
        "ats_recommendations": ats_recommendations,
    }


def generate_resume_ai_feedback(
    resume_text: str,
    extracted: dict[str, Any],
    scoring: dict[str, Any],
    target_role_title: str,
) -> dict[str, Any]:
    """Generate structured resume feedback via Gemini API when configured, or rule-based fallback."""
    api_key = ""
    try:
        api_key = (current_app.config.get("GEMINI_API_KEY") or "").strip()
    except RuntimeError:
        api_key = (os.getenv("GEMINI_API_KEY") or "").strip()

    if not api_key:
        return _build_rule_based_feedback(extracted, scoring, target_role_title)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = f"""
You are a senior technical recruiter and ATS resume coach.
Analyze the student's resume strictly based on the provided extracted facts and text. Do not invent facts absent from the resume.

Target Role: {target_role_title}
Overall Rule Score: {scoring.get('overall_score')}/100
Detected Skills: {extracted.get('technical_skills', [])}
Missing Target Skills: {scoring.get('missing_target_skills', [])}
Missing Sections: {scoring.get('missing_sections', [])}

Resume Text (truncated to 4500 chars):
{resume_text[:4500]}

Return ONLY a valid JSON object with exact keys:
{{
  "personalized_suggestions": [3 to 5 concise actionable strings],
  "missing_skill_recommendations": [2 to 4 concise strings],
  "project_description_improvements": [2 to 3 concise strings],
  "professional_summary_improvement": "one tailored 2-sentence summary suggestion",
  "ats_recommendations": [2 to 3 concise ATS formatting/keyword tips]
}}
""".strip()

        response = client.models.generate_content(
            model=get_gemini_model(),
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.3,
            ),
        )
        raw_json = (response.text or "").strip()
        parsed = json.loads(raw_json)

        return {
            "source": "gemini",
            "gemini_used": True,
            "personalized_suggestions": list(parsed.get("personalized_suggestions", []))[:6],
            "missing_skill_recommendations": list(parsed.get("missing_skill_recommendations", []))[:6],
            "project_description_improvements": list(parsed.get("project_description_improvements", []))[:5],
            "professional_summary_improvement": str(parsed.get("professional_summary_improvement", "")),
            "ats_recommendations": list(parsed.get("ats_recommendations", []))[:5],
        }
    except Exception as exc:
        logger.warning("Gemini API unavailable or returned invalid JSON; using rule-based fallback: %s", exc)
        return _build_rule_based_feedback(extracted, scoring, target_role_title)
