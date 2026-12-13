"""NLP-based resume entity, section, and skill extraction using spaCy & Scikit-learn."""

import re
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

SKILL_DICTIONARY: dict[str, list[str]] = {
    "programming_languages": [
        "Python",
        "Java",
        "C++",
        "C#",
        "JavaScript",
        "TypeScript",
        "SQL",
        "R",
        "Go",
        "Rust",
        "Kotlin",
        "Swift",
        "PHP",
        "Scala",
        "Bash",
        "HTML5",
        "HTML",
        "CSS3",
        "CSS",
    ],
    "frameworks": [
        "Flask",
        "Django",
        "FastAPI",
        "React",
        "Angular",
        "Vue.js",
        "Node.js",
        "Express",
        "Spring Boot",
        "Scikit-learn",
        "TensorFlow",
        "PyTorch",
        "Keras",
        "Pandas",
        "NumPy",
        "spaCy",
        "NLTK",
        "Hugging Face",
        "LangChain",
        "Chart.js",
        "Bootstrap",
        "Tailwind CSS",
        "Matplotlib",
        "Seaborn",
    ],
    "databases": [
        "MySQL",
        "PostgreSQL",
        "MongoDB",
        "Redis",
        "SQLite",
        "Oracle",
        "DynamoDB",
        "Firebase",
        "Snowflake",
        "BigQuery",
    ],
    "tools_and_domains": [
        "Docker",
        "Kubernetes",
        "AWS",
        "GCP",
        "Azure",
        "Git",
        "GitHub",
        "CI/CD",
        "Linux",
        "MLflow",
        "REST API",
        "REST APIs",
        "GraphQL",
        "Tableau",
        "Power BI",
        "Jupyter",
        "Machine Learning",
        "Deep Learning",
        "NLP",
        "Natural Language Processing",
        "Computer Vision",
        "Data Structures",
        "Algorithms",
        "System Design",
        "MLOps",
        "Feature Engineering",
        "Statistics",
        "A/B Testing",
        "Gemini API",
        "TF-IDF",
    ],
}

SECTION_HEADERS = {
    "summary": {"summary", "professional summary", "objective", "profile", "about me"},
    "education": {"education", "academic background", "academics", "qualifications"},
    "skills": {"skills", "technical skills", "core competencies", "technologies", "tech stack"},
    "projects": {"projects", "academic projects", "personal projects", "key projects"},
    "experience": {
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "internships",
        "internship",
    },
    "certifications": {"certifications", "certificates", "licenses", "licenses & certifications", "achievements"},
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4}")
DEGREE_RE = re.compile(
    r"\b(B\.?Tech|M\.?Tech|B\.?E\.?|M\.?E\.?|B\.?Sc|M\.?Sc|BCA|MCA|MBA|Ph\.?D|Bachelor|Master|Diploma)\b",
    re.IGNORECASE,
)

_NLP_INSTANCE = None
_PHRASE_MATCHER = None
_CANONICAL_LOOKUP: dict[str, tuple[str, str]] = {}


def _get_spacy_pipeline():
    """Initialize spaCy NLP pipeline and PhraseMatcher lazily."""
    global _NLP_INSTANCE, _PHRASE_MATCHER, _CANONICAL_LOOKUP
    if _NLP_INSTANCE is not None and _PHRASE_MATCHER is not None:
        return _NLP_INSTANCE, _PHRASE_MATCHER

    import spacy
    from spacy.matcher import PhraseMatcher

    try:
        nlp = spacy.load("en_core_web_sm")
    except OSError:
        nlp = spacy.blank("en")

    matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    _CANONICAL_LOOKUP = {}

    for category, terms in SKILL_DICTIONARY.items():
        patterns = []
        for term in terms:
            _CANONICAL_LOOKUP[term.lower()] = (category, term)
            patterns.append(nlp.make_doc(term))
        matcher.add(category, patterns)

    _NLP_INSTANCE = nlp
    _PHRASE_MATCHER = matcher
    return _NLP_INSTANCE, _PHRASE_MATCHER


def _normalize_header(line: str) -> str:
    return re.sub(r"[:\-–—|_]+", "", line).strip().lower()


def _split_sections(text: str) -> dict[str, list[str]]:
    """Segment resume lines into known sections without inventing missing ones."""
    sections: dict[str, list[str]] = {"header": []}
    current_section = "header"

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        normalized = _normalize_header(line)
        matched_section = None
        if len(normalized.split()) <= 4:
            for sec_name, aliases in SECTION_HEADERS.items():
                if normalized in aliases:
                    matched_section = sec_name
                    break
        if matched_section:
            current_section = matched_section
            sections.setdefault(current_section, [])
        else:
            sections.setdefault(current_section, []).append(line)

    return sections


def _extract_full_name(text: str, doc, extracted_skills_lower: set[str]) -> str | None:
    """Extract candidate name from spaCy PERSON entities or top-line header heuristic."""
    top_lines = [line.strip() for line in text.splitlines() if line.strip()][:5]
    top_block = "\n".join(top_lines)

    # Check spaCy NER if statistical model has ner component
    if doc is not None and doc.has_annotation("ENT_TYPE"):
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                candidate = ent.text.strip()
                if candidate in top_block and 2 <= len(candidate.split()) <= 4:
                    if not EMAIL_RE.search(candidate) and candidate.lower() not in extracted_skills_lower:
                        return candidate

    # Clean structural heuristic on first 3 lines (never invent if line looks like email/skills/header)
    all_headers = {alias for aliases in SECTION_HEADERS.values() for alias in aliases}
    for line in top_lines[:3]:
        # Strip trailing role separator like "Name — Title" or "Name | Title"
        head = re.split(r"\s+[|\-–—]\s+", line)[0].strip()
        if not head or EMAIL_RE.search(head) or PHONE_RE.search(head) or "http" in head.lower():
            continue
        if _normalize_header(head) in all_headers or head.lower() in extracted_skills_lower:
            continue
        words = head.split()
        if 2 <= len(words) <= 4 and all(re.match(r"^[A-Za-z][A-Za-z.'-]*$", w) for w in words):
            return head

    return None


def _extract_bullets_or_entries(lines: list[str], max_items: int = 8) -> list[str]:
    entries: list[str] = []
    for line in lines:
        cleaned = re.sub(r"^[\-\*\u2022\u25cf]+\s*", "", line).strip()
        if len(cleaned) >= 8:
            entries.append(cleaned)
        if len(entries) >= max_items:
            break
    return entries


def compute_tfidf_role_similarity(resume_text: str, role_reference_text: str) -> float:
    """Compute Scikit-learn TF-IDF cosine similarity (0-100) between resume and role text."""
    if not resume_text.strip() or not role_reference_text.strip():
        return 0.0
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform([resume_text, role_reference_text])
    score = float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0])
    return round(min(100.0, max(0.0, score * 100.0)), 1)


def extract_resume_entities(text: str, role_reference_text: str = "") -> dict[str, Any]:
    """Extract structured resume entities, categorized skills, and sections using spaCy."""
    nlp, matcher = _get_spacy_pipeline()
    doc = nlp(text)
    matches = matcher(doc)

    categorized: dict[str, list[str]] = {
        "programming_languages": [],
        "frameworks": [],
        "databases": [],
        "tools_and_domains": [],
    }
    seen_lower: set[str] = set()

    for match_id, start, end in matches:
        span_text = doc[start:end].text.strip()
        key = span_text.lower()
        if key in _CANONICAL_LOOKUP and key not in seen_lower:
            category, canonical = _CANONICAL_LOOKUP[key]
            categorized[category].append(canonical)
            seen_lower.add(key)

    # Preserve deterministic alphabetical or appearance order
    technical_skills = []
    for cat in ("programming_languages", "frameworks", "databases", "tools_and_domains"):
        for skill in categorized[cat]:
            if skill not in technical_skills:
                technical_skills.append(skill)

    sections = _split_sections(text)
    email_match = EMAIL_RE.search(text)
    phone_match = PHONE_RE.search(text)
    full_name = _extract_full_name(text, doc, seen_lower)

    # Education extraction: only from Education section or explicit degree lines
    edu_lines = sections.get("education", [])
    if not edu_lines:
        edu_lines = [line for line in text.splitlines() if DEGREE_RE.search(line)]
    education = _extract_bullets_or_entries(edu_lines, max_items=6)

    cert_lines = sections.get("certifications", [])
    if not cert_lines:
        cert_lines = [
            line.strip()
            for line in text.splitlines()
            if re.search(r"\b(certified|certification|aws certified|coursera|udemy|google cloud)\b", line, re.I)
            and len(line.strip()) < 140
        ]
    certifications = _extract_bullets_or_entries(cert_lines, max_items=6)

    projects = _extract_bullets_or_entries(sections.get("projects", []), max_items=8)
    work_experience = _extract_bullets_or_entries(sections.get("experience", []), max_items=8)

    words = text.split()
    tfidf_similarity = compute_tfidf_role_similarity(text, role_reference_text) if role_reference_text else 0.0

    return {
        "full_name": full_name,
        "email": email_match.group(0) if email_match else None,
        "phone": phone_match.group(0).strip() if phone_match else None,
        "education": education,
        "technical_skills": technical_skills,
        "programming_languages": categorized["programming_languages"],
        "frameworks": categorized["frameworks"],
        "databases": categorized["databases"],
        "certifications": certifications,
        "projects": projects,
        "work_experience": work_experience,
        "detected_sections": [sec for sec in ("summary", "education", "skills", "projects", "experience", "certifications") if sections.get(sec)],
        "word_count": len(words),
        "role_similarity_pct": tfidf_similarity,
    }
