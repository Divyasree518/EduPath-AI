"""Transparent rule-based resume evaluation & scoring rubric (0-100)."""

import re
from typing import Any

METRIC_RE = re.compile(r"\d+%|\d+\s*(?:ms|s|x|k|m|records|users|requests|rows|students)", re.IGNORECASE)
ACTION_VERBS = (
    "built",
    "engineered",
    "designed",
    "implemented",
    "developed",
    "optimized",
    "reduced",
    "improved",
    "trained",
    "deployed",
    "architected",
    "automated",
    "led",
    "created",
)


def evaluate_resume_score(
    raw_text: str,
    extracted: dict[str, Any],
    target_role_title: str,
    target_skills: list[str],
) -> dict[str, Any]:
    """Compute a deterministic, rule-based resume score out of 100 from extracted evidence."""
    technical_skills = extracted.get("technical_skills", [])
    tech_lower = {s.lower() for s in technical_skills}

    matched_target = [s for s in target_skills if s.lower() in tech_lower]
    missing_target = [s for s in target_skills if s.lower() not in tech_lower]

    # 1. Skills Relevance (30 pts)
    if target_skills:
        target_ratio = len(matched_target) / len(target_skills)
        breadth_bonus = min(6.0, len(technical_skills) * 0.6)
        tfidf_bonus = min(4.0, (extracted.get("role_similarity_pct", 0.0) / 100.0) * 6.0)
        skills_score = round(min(30.0, target_ratio * 20.0 + breadth_bonus + tfidf_bonus), 1)
    else:
        skills_score = round(min(30.0, len(technical_skills) * 2.5), 1)

    # 2. Projects (20 pts)
    projects = extracted.get("projects", [])
    project_text = " ".join(projects)
    project_metrics = len(METRIC_RE.findall(project_text))
    if not projects:
        projects_score = 0.0
    else:
        count_pts = min(12.0, len(projects) * 4.0)
        impact_pts = min(8.0, project_metrics * 2.5 + (2.0 if len(project_text) > 120 else 0.0))
        projects_score = round(min(20.0, count_pts + impact_pts), 1)

    # 3. Work Experience (15 pts)
    experience = extracted.get("work_experience", [])
    exp_text = " ".join(experience)
    exp_verbs = sum(1 for v in ACTION_VERBS if re.search(rf"\b{v}\b", exp_text, re.I))
    if not experience:
        experience_score = 0.0
    else:
        experience_score = round(min(15.0, min(9.0, len(experience) * 3.5) + min(6.0, exp_verbs * 1.5)), 1)

    # 4. Education (15 pts)
    education = extracted.get("education", [])
    edu_text = " ".join(education)
    if not education:
        education_score = 0.0
    else:
        has_gpa = bool(re.search(r"\b(cgpa|gpa|percentage|%|\d\.\d{1,2})\b", edu_text, re.I))
        education_score = round(min(15.0, 10.0 + (2.5 if len(education) >= 1 else 0.0) + (2.5 if has_gpa else 0.0)), 1)

    # 5. Certifications (10 pts)
    certifications = extracted.get("certifications", [])
    cert_score = round(min(10.0, len(certifications) * 5.0), 1)

    # 6. Structure & Contact Completeness (10 pts)
    word_count = int(extracted.get("word_count", 0))
    structure_pts = 0.0
    if extracted.get("full_name"):
        structure_pts += 2.0
    if extracted.get("email"):
        structure_pts += 2.0
    if extracted.get("phone"):
        structure_pts += 1.5
    if 180 <= word_count <= 950:
        structure_pts += 2.5
    elif word_count >= 80:
        structure_pts += 1.5
    structure_pts += min(2.0, len(extracted.get("detected_sections", [])) * 0.5)
    structure_score = round(min(10.0, structure_pts), 1)

    overall_score = round(
        skills_score + projects_score + experience_score + education_score + cert_score + structure_score,
        1,
    )

    section_scores = {
        "skills_relevance": {"score": skills_score, "max": 30},
        "projects": {"score": projects_score, "max": 20},
        "experience": {"score": experience_score, "max": 15},
        "education": {"score": education_score, "max": 15},
        "certifications": {"score": cert_score, "max": 10},
        "structure": {"score": structure_score, "max": 10},
    }

    missing_sections = []
    if not projects:
        missing_sections.append("Projects")
    if not experience:
        missing_sections.append("Work Experience / Internships")
    if not education:
        missing_sections.append("Education")
    if not certifications:
        missing_sections.append("Certifications")
    if not extracted.get("email"):
        missing_sections.append("Email Address")
    if not extracted.get("phone"):
        missing_sections.append("Phone Number")

    strengths = []
    if skills_score >= 20:
        strengths.append(f"Strong technical skill alignment ({len(technical_skills)} skills extracted).")
    if projects_score >= 13:
        strengths.append(f"Solid project portfolio with {len(projects)} project entries and measurable impact.")
    if experience_score >= 10:
        strengths.append("Relevant work/internship experience articulated with action verbs.")
    if education_score >= 12:
        strengths.append("Clear academic credentials and GPA/degree details included.")
    if cert_score >= 5:
        strengths.append(f"Includes {len(certifications)} recognized certification(s).")
    if not strengths:
        strengths.append("Document parsed cleanly with readable text structure.")

    weaknesses = []
    if missing_target:
        weaknesses.append(f"Missing target skills for {target_role_title}: {', '.join(missing_target[:5])}.")
    if not projects:
        weaknesses.append("No dedicated Projects section detected.")
    elif project_metrics == 0:
        weaknesses.append("Project bullets lack quantified impact metrics (%, latency, scale).")
    if not experience:
        weaknesses.append("No Work Experience or Internship section detected.")
    if not certifications:
        weaknesses.append("No Certifications section detected.")
    if not extracted.get("phone") or not extracted.get("email"):
        weaknesses.append("Incomplete contact header (missing email or phone number).")

    recommendations = []
    if missing_target:
        recommendations.append(
            f"Build and highlight hands-on experience with {', '.join(missing_target[:4])} for {target_role_title}."
        )
    if project_metrics < 2:
        recommendations.append(
            "Quantify project outcomes with concrete numbers (e.g., accuracy %, response time ms, or dataset size)."
        )
    if missing_sections:
        recommendations.append(f"Add clearly labeled section(s): {', '.join(missing_sections)}.")
    if word_count < 180:
        recommendations.append("Expand project and experience descriptions to 200+ words for stronger ATS context.")

    return {
        "overall_score": overall_score,
        "section_scores": section_scores,
        "matched_target_skills": matched_target,
        "missing_target_skills": missing_target,
        "missing_sections": missing_sections,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "recommendations": recommendations,
        "quantified_metrics_count": len(METRIC_RE.findall(raw_text)),
    }
