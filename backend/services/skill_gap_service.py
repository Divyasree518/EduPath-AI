"""AI-Powered Skill Gap Analyzer service integrated with MySQL, Resume Analyzer & Career Engine."""

import json
import logging
import os
from typing import Any

from flask import current_app

from backend.services.gemini_service import get_gemini_model
from backend.utils.auth_helpers import _parse_json_field
from backend.utils.responses import APIError
from database.db import execute_query, execute_write
from ml.data.career_catalog import CATALOG_BY_TITLE

logger = logging.getLogger(__name__)

SKILL_CATEGORIES = (
    "Programming Languages",
    "Frontend Development",
    "Backend Development",
    "Databases",
    "AI & Machine Learning",
    "Data Analytics",
    "Cloud & DevOps",
    "Tools and Technologies",
)

SKILL_CATEGORY_MAP: dict[str, str] = {
    # Programming Languages
    "python": "Programming Languages",
    "java": "Programming Languages",
    "c++": "Programming Languages",
    "c#": "Programming Languages",
    "c": "Programming Languages",
    "javascript": "Programming Languages",
    "typescript": "Programming Languages",
    "r": "Programming Languages",
    "go": "Programming Languages",
    "rust": "Programming Languages",
    "kotlin": "Programming Languages",
    "swift": "Programming Languages",
    "php": "Programming Languages",
    "scala": "Programming Languages",
    "bash": "Programming Languages",
    # Frontend Development
    "html": "Frontend Development",
    "html5": "Frontend Development",
    "css": "Frontend Development",
    "css3": "Frontend Development",
    "react": "Frontend Development",
    "angular": "Frontend Development",
    "vue.js": "Frontend Development",
    "bootstrap": "Frontend Development",
    "tailwind css": "Frontend Development",
    "chart.js": "Frontend Development",
    # Backend Development
    "flask": "Backend Development",
    "django": "Backend Development",
    "fastapi": "Backend Development",
    "node.js": "Backend Development",
    "express": "Backend Development",
    "spring boot": "Backend Development",
    "rest api": "Backend Development",
    "rest apis": "Backend Development",
    "graphql": "Backend Development",
    "microservices": "Backend Development",
    "system design": "Backend Development",
    # Databases
    "sql": "Databases",
    "mysql": "Databases",
    "postgresql": "Databases",
    "mongodb": "Databases",
    "redis": "Databases",
    "sqlite": "Databases",
    "oracle": "Databases",
    "dynamodb": "Databases",
    "firebase": "Databases",
    "snowflake": "Databases",
    "bigquery": "Databases",
    # AI & Machine Learning
    "machine learning": "AI & Machine Learning",
    "deep learning": "AI & Machine Learning",
    "scikit-learn": "AI & Machine Learning",
    "tensorflow": "AI & Machine Learning",
    "pytorch": "AI & Machine Learning",
    "keras": "AI & Machine Learning",
    "nlp": "AI & Machine Learning",
    "spacy": "AI & Machine Learning",
    "nltk": "AI & Machine Learning",
    "hugging face": "AI & Machine Learning",
    "langchain": "AI & Machine Learning",
    "gemini api": "AI & Machine Learning",
    "computer vision": "AI & Machine Learning",
    "feature engineering": "AI & Machine Learning",
    "mlops": "AI & Machine Learning",
    "mlflow": "AI & Machine Learning",
    # Data Analytics
    "pandas": "Data Analytics",
    "numpy": "Data Analytics",
    "statistics": "Data Analytics",
    "tableau": "Data Analytics",
    "power bi": "Data Analytics",
    "matplotlib": "Data Analytics",
    "seaborn": "Data Analytics",
    "a/b testing": "Data Analytics",
    "excel": "Data Analytics",
    # Cloud & DevOps
    "aws": "Cloud & DevOps",
    "gcp": "Cloud & DevOps",
    "azure": "Cloud & DevOps",
    "docker": "Cloud & DevOps",
    "kubernetes": "Cloud & DevOps",
    "ci/cd": "Cloud & DevOps",
    "linux": "Cloud & DevOps",
    "terraform": "Cloud & DevOps",
    "cloud security": "Cloud & DevOps",
    # Tools and Technologies (including CS fundamentals & security)
    "git": "Tools and Technologies",
    "github": "Tools and Technologies",
    "pytest": "Tools and Technologies",
    "jupyter": "Tools and Technologies",
    "data structures": "Tools and Technologies",
    "algorithms": "Tools and Technologies",
    "cybersecurity": "Tools and Technologies",
    "network security": "Tools and Technologies",
    "siem": "Tools and Technologies",
    "penetration testing": "Tools and Technologies",
    "owasp": "Tools and Technologies",
    "firewalls": "Tools and Technologies",
    "cryptography": "Tools and Technologies",
}

SKILL_KNOWLEDGE: dict[str, dict[str, str]] = {
    "Python": {
        "description": "General-purpose programming language widely used for backend APIs, automation, data analysis, and ML.",
        "why_it_matters": "Serves as the foundational language across backend services, data pipelines, and AI workflows.",
        "project": "Build a modular CLI data processor with unit tests and structured logging.",
    },
    "Java": {
        "description": "Object-oriented, strongly typed language powering enterprise backend systems and microservices.",
        "why_it_matters": "Core requirement for enterprise software engineering and Spring Boot backend platforms.",
        "project": "Implement a multi-layered REST service with OOP design patterns and JUnit tests.",
    },
    "Spring Boot": {
        "description": "Java framework for building production-ready web services and microservices.",
        "why_it_matters": "Accelerates dependency injection, REST controllers, and database integration in Java backends.",
        "project": "Build a Student Enrollment REST API using Spring Boot, JPA, and MySQL.",
    },
    "Flask": {
        "description": "Lightweight Python web framework for modular REST APIs and ML model serving.",
        "why_it_matters": "Enables fast, clean API backends connecting databases and machine learning inference.",
        "project": "Create a blueprint-structured Flask API with validation, error handlers, and MySQL persistence.",
    },
    "Django": {
        "description": "Full-featured Python web framework with ORM, admin panel, and authentication.",
        "why_it_matters": "Widely adopted for rapid database-backed Python web applications.",
        "project": "Develop an inventory management web app using Django ORM and PostgreSQL.",
    },
    "JavaScript": {
        "description": "Core scripting language for interactive browser UIs and asynchronous web requests.",
        "why_it_matters": "Essential for building responsive frontend workflows and full-stack applications.",
        "project": "Build an interactive analytics dashboard consuming REST APIs with dynamic DOM updates.",
    },
    "HTML": {
        "description": "Semantic markup language structuring accessible web interfaces.",
        "why_it_matters": "Forms the structural backbone of every browser-based user interface.",
        "project": "Design an accessible multi-section responsive dashboard layout.",
    },
    "CSS": {
        "description": "Styling language governing responsive grids, typography, and component states.",
        "why_it_matters": "Enables clean SaaS layouts and mobile-friendly visual hierarchy.",
        "project": "Create a responsive CSS Grid/Flexbox component library with theme variables.",
    },
    "React": {
        "description": "Component-based JavaScript UI library for stateful single-page applications.",
        "why_it_matters": "Dominant frontend library expected in Full Stack Developer roles.",
        "project": "Build a filterable task & skill tracker with reusable React hooks.",
    },
    "Node.js": {
        "description": "JavaScript server runtime for building fast APIs and full-stack JS services.",
        "why_it_matters": "Allows sharing JavaScript across frontend and backend layers.",
        "project": "Build an Express REST API with JWT middleware and database persistence.",
    },
    "SQL": {
        "description": "Declarative query language for relational databases, joins, aggregations, and indexing.",
        "why_it_matters": "Required across software, analytics, and ML roles to retrieve and model structured data.",
        "project": "Write analytical SQL queries using JOINs, CTEs, and window functions on a student schema.",
    },
    "REST APIs": {
        "description": "HTTP architectural pattern for stateless client-server JSON communication.",
        "why_it_matters": "Connects frontends, mobile apps, databases, and AI inference services.",
        "project": "Design and document a versioned CRUD REST API with status codes and pagination.",
    },
    "Git": {
        "description": "Distributed version control system for branching, code review, and collaboration.",
        "why_it_matters": "Standard engineering workflow required across every software and data team.",
        "project": "Manage a feature-branch workflow with pull requests and clean commit history.",
    },
    "Pandas": {
        "description": "Python tabular data manipulation library for cleaning, merging, and aggregation.",
        "why_it_matters": "Core tool for exploratory data analysis and ML feature preparation.",
        "project": "Clean a noisy multi-table CSV dataset and produce summary cohort metrics.",
    },
    "NumPy": {
        "description": "High-performance numerical computing library for vectorized array operations.",
        "why_it_matters": "Underlies Scikit-learn, Pandas, and deep learning tensor computation.",
        "project": "Implement matrix similarity calculations and numerical normalization from scratch.",
    },
    "Scikit-learn": {
        "description": "Python machine learning library for preprocessing pipelines, classification, and regression.",
        "why_it_matters": "Industry standard for classical ML modeling, cross-validation, and evaluation.",
        "project": "Train and compare two Scikit-learn pipelines with ColumnTransformer and held-out evaluation.",
    },
    "Machine Learning": {
        "description": "Supervised and unsupervised modeling, validation, and bias-variance optimization.",
        "why_it_matters": "Core competency for predictive modeling and intelligent decision engines.",
        "project": "Build an end-to-end classification model with feature selection and error analysis.",
    },
    "Deep Learning": {
        "description": "Neural network architectures for unstructured text, vision, and representation learning.",
        "why_it_matters": "Essential for modern AI Engineer and ML Engineer roles.",
        "project": "Train a multi-layer neural network with early stopping and validation tracking.",
    },
    "TensorFlow": {
        "description": "Deep learning framework for training and serving neural network models.",
        "why_it_matters": "Commonly requested in production ML and computer vision/NLP pipelines.",
        "project": "Build and export a Keras/TensorFlow classifier with evaluation curves.",
    },
    "PyTorch": {
        "description": "Dynamic deep learning framework widely used in NLP, transformers, and research.",
        "why_it_matters": "Preferred framework for modern LLM fine-tuning and neural architectures.",
        "project": "Implement a custom Dataset, DataLoader, and training loop in PyTorch.",
    },
    "NLP": {
        "description": "Techniques for tokenization, entity extraction, embeddings, and text classification.",
        "why_it_matters": "Powers document analyzers, search systems, and LLM applications.",
        "project": "Build an entity and keyword extractor using spaCy and TF-IDF similarity.",
    },
    "spaCy": {
        "description": "Production NLP library for tokenization, NER, and phrase matching.",
        "why_it_matters": "Enables fast, deterministic information extraction from resumes and documents.",
        "project": "Create a PhraseMatcher pipeline to extract domain terms from unstructured text.",
    },
    "Gemini API": {
        "description": "Generative AI API for structured reasoning, summarization, and assistant workflows.",
        "why_it_matters": "Core skill for modern AI Engineers building LLM-integrated products.",
        "project": "Integrate structured JSON Gemini prompts with safe deterministic fallbacks.",
    },
    "LangChain": {
        "description": "Framework for orchestrating LLM chains, retrieval pipelines, and tool calls.",
        "why_it_matters": "Accelerates building retrieval-augmented generation (RAG) systems.",
        "project": "Build a document Q&A retrieval pipeline over local study notes.",
    },
    "Statistics": {
        "description": "Probability distributions, hypothesis testing, confidence intervals, and correlation.",
        "why_it_matters": "Required to validate A/B tests, model assumptions, and business metrics.",
        "project": "Run a hypothesis test and confidence interval analysis on sample experiment data.",
    },
    "Tableau": {
        "description": "Business intelligence tool for interactive visual dashboards and KPI storytelling.",
        "why_it_matters": "Frequently required for Data Analyst stakeholder reporting.",
        "project": "Design an interactive cohort & retention dashboard from clean CSV data.",
    },
    "Power BI": {
        "description": "Microsoft BI platform for DAX measures, data modeling, and executive reports.",
        "why_it_matters": "High-demand analytics skill for enterprise reporting teams.",
        "project": "Build a multi-page sales/performance report with calculated DAX metrics.",
    },
    "Data Structures": {
        "description": "Arrays, hash maps, trees, graphs, heaps, and complexity tradeoffs.",
        "why_it_matters": "Essential for technical interviews and writing memory/time-efficient code.",
        "project": "Implement a graph shortest-path and LRU cache utility with unit tests.",
    },
    "Algorithms": {
        "description": "Sorting, searching, dynamic programming, and greedy/graph problem solving.",
        "why_it_matters": "Core evaluation area in Software Engineer hiring loops.",
        "project": "Solve and benchmark 20 algorithmic problems across trees, graphs, and DP.",
    },
    "System Design": {
        "description": "Designing scalable APIs, caching, database indexing, and fault-tolerant architectures.",
        "why_it_matters": "Differentiates strong backend, cloud, and software engineering candidates.",
        "project": "Draft an architecture diagram and schema for a multi-tenant web platform.",
    },
    "Linux": {
        "description": "Unix shell administration, process management, permissions, and networking.",
        "why_it_matters": "Critical for cloud deployment, DevOps, and cybersecurity workflows.",
        "project": "Write shell automation scripts for log parsing and service health checks.",
    },
    "Network Security": {
        "description": "TCP/IP protocols, firewalls, TLS, intrusion detection, and traffic inspection.",
        "why_it_matters": "Foundational competency for Cybersecurity Analyst roles.",
        "project": "Analyze packet captures and document firewall rules for a segmented subnet.",
    },
    "Cybersecurity": {
        "description": "Threat modeling, OWASP vulnerabilities, access control, and incident response.",
        "why_it_matters": "Core domain knowledge for securing applications and enterprise infrastructure.",
        "project": "Conduct a security audit checklist against OWASP Top 10 on a sample web app.",
    },
    "SIEM": {
        "description": "Security Information and Event Management for log correlation and alert triage.",
        "why_it_matters": "Primary toolset used in Security Operations Center (SOC) monitoring.",
        "project": "Create log-parsing detection rules for brute-force and anomalous login events.",
    },
    "Penetration Testing": {
        "description": "Ethical vulnerability scanning, exploitation verification, and remediation reporting.",
        "why_it_matters": "Validates defensive controls across APIs and networks.",
        "project": "Perform an authorized vulnerability assessment on a local lab target and write a remediation report.",
    },
    "AWS": {
        "description": "Cloud compute, storage, IAM, networking, and managed database services.",
        "why_it_matters": "Most widely requested cloud platform in Cloud & MLOps engineering.",
        "project": "Design an IAM-scoped EC2 + RDS deployment architecture with environment secrets.",
    },
    "Docker": {
        "description": "Containerization for reproducible application and ML runtime packaging.",
        "why_it_matters": "Bridges development and production across Cloud, MLOps, and Backend teams.",
        "project": "Write a multi-stage Dockerfile and compose setup for a Flask + MySQL app.",
    },
    "Kubernetes": {
        "description": "Container orchestration for automated scaling, rollouts, and service discovery.",
        "why_it_matters": "Core platform skill for Cloud Engineers managing distributed workloads.",
        "project": "Define Deployment, Service, and ConfigMap manifests for a stateless REST API.",
    },
    "CI/CD": {
        "description": "Automated testing, linting, and deployment pipelines on code changes.",
        "why_it_matters": "Ensures reliable, repeatable software releases.",
        "project": "Configure a pipeline running pytest and syntax checks on every commit.",
    },
}


def _iso(val: Any) -> str | None:
    return val.isoformat() if hasattr(val, "isoformat") else (str(val) if val is not None else None)


def categorize_skill(skill_name: str) -> str:
    """Map a skill name deterministically into one of the 8 standard categories."""
    cleaned = (skill_name or "").strip().lower()
    if cleaned in SKILL_CATEGORY_MAP:
        return SKILL_CATEGORY_MAP[cleaned]
    if any(k in cleaned for k in ("sql", "mongo", "redis", "postgres", "db")):
        return "Databases"
    if any(k in cleaned for k in ("react", "vue", "angular", "html", "css", "ui")):
        return "Frontend Development"
    if any(k in cleaned for k in ("flask", "django", "spring", "node", "api", "backend")):
        return "Backend Development"
    if any(k in cleaned for k in ("ml", "ai", "deep", "nlp", "torch", "tensor", "keras", "llm")):
        return "AI & Machine Learning"
    if any(k in cleaned for k in ("pandas", "numpy", "data", "tableau", "power bi", "stat")):
        return "Data Analytics"
    if any(k in cleaned for k in ("aws", "gcp", "azure", "docker", "kube", "cloud", "ci/cd", "linux")):
        return "Cloud & DevOps"
    return "Tools and Technologies"


def _skill_info(skill_name: str, category: str) -> dict[str, str]:
    if skill_name in SKILL_KNOWLEDGE:
        return SKILL_KNOWLEDGE[skill_name]
    return {
        "description": f"{skill_name} competency within {category}.",
        "why_it_matters": f"Strengthens practical execution in {category} tasks for the target role.",
        "project": f"Build a focused mini-project applying {skill_name} in a real-world workflow.",
    }


def _sync_users_json_skills(user_id: int) -> None:
    """Keep users.skills JSON column synchronized with user_skills rows."""
    rows = execute_query(
        "SELECT skill_name FROM user_skills WHERE user_id = %s ORDER BY skill_name ASC",
        (user_id,),
    )
    skill_names = [r["skill_name"] for r in rows]
    execute_write("UPDATE users SET skills = %s WHERE id = %s", (json.dumps(skill_names), user_id))


def collect_and_sync_student_skills(user: dict[str, Any]) -> dict[str, Any]:
    """Retrieve student skills from Resume, Profile, Career Engine & Manual entries without inventing data."""
    user_id = int(user["id"])

    # 1. Existing rows in user_skills
    existing_rows = execute_query(
        """
        SELECT id, skill_name, category, proficiency_level, source, updated_at
        FROM user_skills
        WHERE user_id = %s
        ORDER BY skill_name ASC
        """,
        (user_id,),
    )
    by_lower: dict[str, dict[str, Any]] = {r["skill_name"].strip().lower(): r for r in existing_rows}

    discovered: list[tuple[str, str]] = []

    # 2. Student profile skills (users.skills)
    for sk in user.get("skills") or []:
        s = str(sk).strip()
        if s:
            discovered.append((s, "profile"))

    # 3. Resume Analyzer results (latest analyzed resume)
    resumes = execute_query(
        """
        SELECT detected_skills, analysis_result
        FROM resumes
        WHERE user_id = %s
        ORDER BY created_at DESC, id DESC
        LIMIT 3
        """,
        (user_id,),
    )
    for r in resumes:
        det = _parse_json_field(r.get("detected_skills"), [])
        if isinstance(det, list):
            for sk in det:
                s = str(sk).strip()
                if s:
                    discovered.append((s, "resume"))
        analysis = _parse_json_field(r.get("analysis_result"), {})
        if isinstance(analysis, dict):
            ext = analysis.get("extracted", {})
            if isinstance(ext, dict):
                for key in ("programming_languages", "frameworks", "databases", "technical_skills"):
                    for sk in ext.get(key) or []:
                        s = str(sk).strip()
                        if s:
                            discovered.append((s, "resume"))

    # 4. Career Recommendation results (matching skills from saved career_fit predictions)
    preds = execute_query(
        """
        SELECT details
        FROM predictions
        WHERE user_id = %s AND prediction_type = 'career_fit'
        ORDER BY created_at DESC, id DESC
        LIMIT 5
        """,
        (user_id,),
    )
    for p in preds:
        det = _parse_json_field(p.get("details"), {})
        if isinstance(det, dict):
            for sk in det.get("matching_skills") or []:
                s = str(sk).strip()
                if s:
                    discovered.append((s, "career"))

    # Insert newly discovered skills into user_skills without overwriting manual edits/proficiency
    inserted_any = False
    for skill_name, source in discovered:
        low = skill_name.lower()
        if low not in by_lower:
            category = categorize_skill(skill_name)
            execute_write(
                """
                INSERT IGNORE INTO user_skills (user_id, skill_name, category, proficiency_level, source)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (user_id, skill_name[:100], category, None, source),
            )
            by_lower[low] = {"skill_name": skill_name}
            inserted_any = True

    if inserted_any:
        _sync_users_json_skills(user_id)

    final_rows = execute_query(
        """
        SELECT id, skill_name, category, proficiency_level, source, updated_at
        FROM user_skills
        WHERE user_id = %s
        ORDER BY category ASC, skill_name ASC
        """,
        (user_id,),
    )

    skills = [
        {
            "id": int(r["id"]),
            "skill_name": r["skill_name"],
            "category": r["category"],
            "proficiency_level": int(r["proficiency_level"]) if r.get("proficiency_level") is not None else None,
            "source": r["source"],
            "updated_at": _iso(r.get("updated_at")),
        }
        for r in final_rows
    ]

    grouped: dict[str, list[dict[str, Any]]] = {cat: [] for cat in SKILL_CATEGORIES}
    for sk in skills:
        grouped.setdefault(sk["category"], []).append(sk)

    return {
        "skills": skills,
        "by_category": grouped,
        "total_skills": len(skills),
    }


def add_manual_skill(user_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Add a manual student skill to user_skills and sync users.skills."""
    if not isinstance(data, dict):
        raise APIError("Request body must be a JSON object.", status_code=400, code="INVALID_PAYLOAD")

    skill_name = (data.get("skill_name") or "").strip()
    if not skill_name or len(skill_name) > 100:
        raise APIError("skill_name must be between 1 and 100 characters.", status_code=400, code="VALIDATION_ERROR")

    category = (data.get("category") or "").strip() or categorize_skill(skill_name)
    if category not in SKILL_CATEGORIES:
        raise APIError(
            f"Invalid category. Choose one of: {', '.join(SKILL_CATEGORIES)}.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    proficiency = _parse_optional_proficiency(data.get("proficiency_level"))

    existing = execute_query(
        "SELECT id FROM user_skills WHERE user_id = %s AND LOWER(skill_name) = LOWER(%s) LIMIT 1",
        (user_id, skill_name),
        fetch_one=True,
    )
    if existing:
        raise APIError(f"Skill '{skill_name}' already exists in your skill list.", status_code=409, code="DUPLICATE_SKILL")

    res = execute_write(
        """
        INSERT INTO user_skills (user_id, skill_name, category, proficiency_level, source)
        VALUES (%s, %s, %s, %s, 'manual')
        """,
        (user_id, skill_name, category, proficiency),
    )
    _sync_users_json_skills(user_id)

    row = execute_query(
        "SELECT id, skill_name, category, proficiency_level, source, updated_at FROM user_skills WHERE id = %s AND user_id = %s",
        (res["lastrowid"], user_id),
        fetch_one=True,
    )
    return _serialize_skill_row(row)


def update_manual_skill(user_id: int, skill_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Update a student-owned skill's name, category, or proficiency_level."""
    if not isinstance(data, dict):
        raise APIError("Request body must be a JSON object.", status_code=400, code="INVALID_PAYLOAD")

    existing = execute_query(
        "SELECT id, skill_name, category, proficiency_level FROM user_skills WHERE id = %s AND user_id = %s LIMIT 1",
        (skill_id, user_id),
        fetch_one=True,
    )
    if not existing:
        raise APIError("Skill not found.", status_code=404, code="SKILL_NOT_FOUND")

    skill_name = (data.get("skill_name") or existing["skill_name"]).strip()
    if not skill_name or len(skill_name) > 100:
        raise APIError("skill_name must be between 1 and 100 characters.", status_code=400, code="VALIDATION_ERROR")

    category = (data.get("category") or existing["category"]).strip()
    if category not in SKILL_CATEGORIES:
        raise APIError("Invalid skill category.", status_code=400, code="VALIDATION_ERROR")

    if "proficiency_level" in data:
        proficiency = _parse_optional_proficiency(data.get("proficiency_level"))
    else:
        proficiency = existing["proficiency_level"]

    execute_write(
        """
        UPDATE user_skills
        SET skill_name = %s, category = %s, proficiency_level = %s
        WHERE id = %s AND user_id = %s
        """,
        (skill_name, category, proficiency, skill_id, user_id),
    )
    _sync_users_json_skills(user_id)

    row = execute_query(
        "SELECT id, skill_name, category, proficiency_level, source, updated_at FROM user_skills WHERE id = %s AND user_id = %s",
        (skill_id, user_id),
        fetch_one=True,
    )
    return _serialize_skill_row(row)


def delete_manual_skill(user_id: int, skill_id: int) -> dict[str, Any]:
    """Delete a student-owned skill from user_skills and sync users.skills."""
    existing = execute_query(
        "SELECT id FROM user_skills WHERE id = %s AND user_id = %s LIMIT 1",
        (skill_id, user_id),
        fetch_one=True,
    )
    if not existing:
        raise APIError("Skill not found.", status_code=404, code="SKILL_NOT_FOUND")

    execute_write("DELETE FROM user_skills WHERE id = %s AND user_id = %s", (skill_id, user_id))
    _sync_users_json_skills(user_id)
    return {"deleted": True, "skill_id": int(skill_id)}


def _parse_optional_proficiency(val: Any) -> int | None:
    if val is None or val == "":
        return None
    if isinstance(val, bool):
        raise APIError("proficiency_level must be an integer between 1 and 100.", status_code=400, code="VALIDATION_ERROR")
    try:
        num = int(val)
    except (TypeError, ValueError) as exc:
        raise APIError("proficiency_level must be an integer between 1 and 100.", status_code=400, code="VALIDATION_ERROR") from exc
    if num < 1 or num > 100:
        raise APIError("proficiency_level must be between 1 and 100.", status_code=400, code="VALIDATION_ERROR")
    return num


def _serialize_skill_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "skill_name": row["skill_name"],
        "category": row["category"],
        "proficiency_level": int(row["proficiency_level"]) if row.get("proficiency_level") is not None else None,
        "source": row["source"],
        "updated_at": _iso(row.get("updated_at")),
    }


def get_careers_with_skill_requirements() -> list[dict[str, Any]]:
    """Load career roles and categorized skill requirements (Essential, Important, Optional) from MySQL."""
    roles = execute_query(
        """
        SELECT id, title, category, description, preferred_skills, avg_salary_range, demand_trend
        FROM career_roles
        ORDER BY id ASC
        """
    )
    role_skills = execute_query(
        """
        SELECT role_id, skill_name, required_level, importance
        FROM role_skills
        ORDER BY required_level DESC, skill_name ASC
        """
    )
    by_role: dict[int, list[dict[str, Any]]] = {}
    for rs in role_skills:
        by_role.setdefault(int(rs["role_id"]), []).append(rs)

    result = []
    for role in roles:
        rid = int(role["id"])
        req_rows = by_role.get(rid, [])
        pref = _parse_json_field(role.get("preferred_skills"), None)
        if not isinstance(pref, list):
            pref = CATALOG_BY_TITLE.get(role["title"], {}).get("preferred_skills", [])

        essential = []
        important = []
        for rs in req_rows:
            cat = categorize_skill(rs["skill_name"])
            info = _skill_info(rs["skill_name"], cat)
            entry = {
                "skill_name": rs["skill_name"],
                "category": cat,
                "required_level": int(rs["required_level"]),
                "importance": rs["importance"],
                "description": info["description"],
            }
            if int(rs["required_level"]) >= 82 or rs["importance"] == "core" and int(rs["required_level"]) >= 82:
                entry["tier"] = "Essential"
                essential.append(entry)
            else:
                entry["tier"] = "Important"
                important.append(entry)

        optional = []
        req_lower = {r["skill_name"].lower() for r in req_rows}
        for p in pref:
            if str(p).lower() in req_lower:
                continue
            cat = categorize_skill(str(p))
            info = _skill_info(str(p), cat)
            optional.append(
                {
                    "skill_name": str(p),
                    "category": cat,
                    "required_level": 60,
                    "importance": "optional",
                    "tier": "Optional",
                    "description": info["description"],
                }
            )

        result.append(
            {
                "id": rid,
                "title": role["title"],
                "category": role["category"],
                "description": role["description"],
                "avg_salary_range": role.get("avg_salary_range") or "",
                "demand_trend": role.get("demand_trend") or "",
                "essential_skills": essential,
                "important_skills": important,
                "optional_skills": optional,
                "total_required_skills": len(req_rows),
            }
        )
    return result


def _generate_gap_explanation(
    role_title: str,
    match_pct: float,
    matched: list[dict],
    partial: list[dict],
    missing: list[dict],
) -> dict[str, Any]:
    """Use Gemini API for explanation when configured; otherwise deterministic rule-based summary."""
    api_key = ""
    try:
        api_key = (current_app.config.get("GEMINI_API_KEY") or "").strip()
    except RuntimeError:
        api_key = (os.getenv("GEMINI_API_KEY") or "").strip()

    rule_summary = (
        f"You matched {len(matched)} of {len(matched) + len(partial) + len(missing)} required skills "
        f"for {role_title} ({match_pct:.1f}% match). "
        + (
            f"Prioritize closing {', '.join(m['skill_name'] for m in missing[:3])} first."
            if missing
            else "All required skills are currently covered."
        )
    )

    if not api_key:
        return {"source": "rule_based", "gemini_used": False, "overview_summary": rule_summary}

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = f"""
Provide a concise 2-sentence career skill-gap explanation strictly from these facts. Do not invent courses, certifications, or URLs.
Target Role: {role_title}
Match Percentage: {match_pct}%
Matched: {[m['skill_name'] for m in matched]}
Partially Matched: {[p['skill_name'] for p in partial]}
Missing: {[m['skill_name'] for m in missing]}

Return JSON: {{"overview_summary": "..."}}
""".strip()

        resp = client.models.generate_content(
            model=get_gemini_model(),
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
        )
        parsed = json.loads((resp.text or "").strip())
        summary = str(parsed.get("overview_summary") or "").strip() or rule_summary
        return {"source": "gemini", "gemini_used": True, "overview_summary": summary}
    except Exception as exc:
        logger.warning("Gemini skill-gap explanation fallback activated: %s", exc)
        return {"source": "rule_based", "gemini_used": False, "overview_summary": rule_summary}


def analyze_skill_gap(user: dict[str, Any], role_id: int) -> dict[str, Any]:
    """Compare student's verified skills against selected career requirements and persist in MySQL."""
    try:
        rid = int(role_id)
    except (TypeError, ValueError) as exc:
        raise APIError("Valid integer role_id is required.", status_code=400, code="VALIDATION_ERROR") from exc

    careers = get_careers_with_skill_requirements()
    target_career = next((c for c in careers if c["id"] == rid), None)
    if not target_career:
        raise APIError("Selected career role does not exist.", status_code=404, code="CAREER_NOT_FOUND")

    student_profile = collect_and_sync_student_skills(user)
    student_skills = student_profile["skills"]
    student_map = {s["skill_name"].strip().lower(): s for s in student_skills}

    required_entries = [*target_career["essential_skills"], *target_career["important_skills"]]
    optional_entries = target_career["optional_skills"]

    matched_skills = []
    partially_matched_skills = []
    missing_skills = []
    score_sum = 0.0

    for req in required_entries:
        name = req["skill_name"]
        target_lvl = int(req["required_level"])
        cat = req["category"]
        info = _skill_info(name, cat)
        priority = "high" if target_lvl >= 82 else "medium"
        owned = student_map.get(name.lower())

        if owned is None:
            gap_pts = target_lvl
            est_hours = max(4, round(gap_pts * 0.18))
            missing_skills.append(
                {
                    "skill_name": name,
                    "category": cat,
                    "tier": req["tier"],
                    "priority": priority,
                    "current_level": 0,
                    "required_level": target_lvl,
                    "gap_score": gap_pts,
                    "estimated_hours": est_hours,
                    "description": info["description"],
                    "why_it_matters": info["why_it_matters"],
                    "suggested_project": info["project"],
                }
            )
        else:
            prof = owned.get("proficiency_level")
            if prof is not None and prof < target_lvl:
                ratio = round(prof / target_lvl, 2)
                score_sum += ratio
                gap_pts = target_lvl - prof
                partially_matched_skills.append(
                    {
                        "skill_name": name,
                        "category": cat,
                        "tier": req["tier"],
                        "priority": "medium" if gap_pts < 20 else priority,
                        "current_level": prof,
                        "required_level": target_lvl,
                        "gap_score": gap_pts,
                        "estimated_hours": max(3, round(gap_pts * 0.25)),
                        "source": owned["source"],
                        "description": info["description"],
                        "why_it_matters": info["why_it_matters"],
                        "suggested_project": info["project"],
                    }
                )
            else:
                score_sum += 1.0
                matched_skills.append(
                    {
                        "skill_name": name,
                        "category": cat,
                        "tier": req["tier"],
                        "current_level": prof if prof is not None else target_lvl,
                        "has_proficiency_evidence": prof is not None,
                        "required_level": target_lvl,
                        "source": owned["source"],
                    }
                )

    total_required = len(required_entries)
    match_percentage = round((score_sum / total_required) * 100.0, 1) if total_required > 0 else 0.0

    # Optional preferred skills missing (Low priority recommendations)
    optional_missing = []
    for opt in optional_entries:
        name = opt["skill_name"]
        if name.lower() not in student_map:
            cat = opt["category"]
            info = _skill_info(name, cat)
            optional_missing.append(
                {
                    "skill_name": name,
                    "category": cat,
                    "tier": "Optional",
                    "priority": "low",
                    "current_level": 0,
                    "required_level": 60,
                    "gap_score": 60,
                    "estimated_hours": 6,
                    "description": info["description"],
                    "why_it_matters": info["why_it_matters"],
                    "suggested_project": info["project"],
                }
            )

    all_gaps_prioritized = sorted(
        [*missing_skills, *partially_matched_skills, *optional_missing[:3]],
        key=lambda item: ({"high": 0, "medium": 1, "low": 2}[item["priority"]], -item["gap_score"]),
    )

    priority_groups = {
        "high": [g for g in all_gaps_prioritized if g["priority"] == "high"],
        "medium": [g for g in all_gaps_prioritized if g["priority"] == "medium"],
        "low": [g for g in all_gaps_prioritized if g["priority"] == "low"],
    }

    learning_order = [
        {
            "step": idx + 1,
            "skill_name": g["skill_name"],
            "priority": g["priority"],
            "estimated_hours": g["estimated_hours"],
            "why_it_matters": g["why_it_matters"],
            "suggested_project": g["suggested_project"],
        }
        for idx, g in enumerate(all_gaps_prioritized)
    ]

    explanation = _generate_gap_explanation(
        target_career["title"], match_percentage, matched_skills, partially_matched_skills, missing_skills
    )

    calculation_explanation = (
        f"Skill Match Percentage = (Matched Credit / Total Required Skills) × 100 = "
        f"({round(score_sum, 2)} / {total_required}) × 100 = {match_percentage}%."
        if total_required > 0
        else "No required skills configured for this role."
    )

    user_id = int(user["id"])

    # Sync per-skill rows into existing `skill_gaps` table for Dashboard compatibility
    execute_write("DELETE FROM skill_gaps WHERE user_id = %s AND role_id = %s", (user_id, rid))
    for m in matched_skills:
        execute_write(
            """
            INSERT INTO skill_gaps (user_id, role_id, skill_name, current_level, target_level, gap_score, priority, estimated_hours)
            VALUES (%s, %s, %s, %s, %s, 0, 'low', 0)
            """,
            (user_id, rid, m["skill_name"], m["current_level"], m["required_level"]),
        )
    for g in [*partially_matched_skills, *missing_skills]:
        execute_write(
            """
            INSERT INTO skill_gaps (user_id, role_id, skill_name, current_level, target_level, gap_score, priority, estimated_hours)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (user_id, rid, g["skill_name"], g["current_level"], g["required_level"], g["gap_score"], g["priority"], g["estimated_hours"]),
        )

    existing_skill_names = [s["skill_name"] for s in student_skills]
    analysis_details = {
        "role_title": target_career["title"],
        "role_category": target_career["category"],
        "student_by_category": student_profile["by_category"],
        "calculation_explanation": calculation_explanation,
        "priority_groups": priority_groups,
        "learning_order": learning_order,
        "recommended_skills_to_learn": [g["skill_name"] for g in all_gaps_prioritized[:6]],
        "explanation": explanation,
    }

    write_res = execute_write(
        """
        INSERT INTO skill_gap_analyses (
            user_id, role_id, match_percentage, total_required_skills,
            matched_count, missing_count, existing_skills, matched_skills,
            partially_matched_skills, missing_skills, analysis_details
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            rid,
            match_percentage,
            total_required,
            len(matched_skills),
            len(missing_skills),
            json.dumps(existing_skill_names),
            json.dumps(matched_skills),
            json.dumps(partially_matched_skills),
            json.dumps(missing_skills),
            json.dumps(analysis_details),
        ),
    )

    return get_analysis_detail(user_id, int(write_res["lastrowid"]))


def get_analysis_history(user_id: int) -> list[dict[str, Any]]:
    """Return all saved skill-gap analyses strictly belonging to the authenticated user."""
    rows = execute_query(
        """
        SELECT
            sga.id,
            sga.role_id,
            cr.title AS role_title,
            sga.match_percentage,
            sga.total_required_skills,
            sga.matched_count,
            sga.missing_count,
            sga.analyzed_at
        FROM skill_gap_analyses sga
        JOIN career_roles cr ON sga.role_id = cr.id
        WHERE sga.user_id = %s
        ORDER BY sga.analyzed_at DESC, sga.id DESC
        """,
        (user_id,),
    )
    return [
        {
            "id": int(r["id"]),
            "role_id": int(r["role_id"]),
            "role_title": r["role_title"],
            "match_percentage": float(r["match_percentage"]),
            "total_required_skills": int(r["total_required_skills"]),
            "matched_count": int(r["matched_count"]),
            "missing_count": int(r["missing_count"]),
            "analyzed_at": _iso(r.get("analyzed_at")),
        }
        for r in rows
    ]


def get_analysis_detail(user_id: int, analysis_id: int) -> dict[str, Any]:
    """Fetch a single skill-gap analysis snapshot strictly owned by the authenticated user."""
    row = execute_query(
        """
        SELECT
            sga.*,
            cr.title AS role_title,
            cr.category AS role_category
        FROM skill_gap_analyses sga
        JOIN career_roles cr ON sga.role_id = cr.id
        WHERE sga.id = %s AND sga.user_id = %s
        LIMIT 1
        """,
        (analysis_id, user_id),
        fetch_one=True,
    )
    if not row:
        raise APIError("Skill gap analysis not found.", status_code=404, code="ANALYSIS_NOT_FOUND")

    existing_skills = _parse_json_field(row.get("existing_skills"), [])
    matched_skills = _parse_json_field(row.get("matched_skills"), [])
    partial_skills = _parse_json_field(row.get("partially_matched_skills"), [])
    missing_skills = _parse_json_field(row.get("missing_skills"), [])
    details = _parse_json_field(row.get("analysis_details"), {})

    return {
        "id": int(row["id"]),
        "role_id": int(row["role_id"]),
        "role_title": row["role_title"],
        "role_category": row["role_category"],
        "match_percentage": float(row["match_percentage"]),
        "total_required_skills": int(row["total_required_skills"]),
        "matched_count": int(row["matched_count"]),
        "partially_matched_count": len(partial_skills),
        "missing_count": int(row["missing_count"]),
        "existing_skills": existing_skills,
        "matched_skills": matched_skills,
        "partially_matched_skills": partial_skills,
        "missing_skills": missing_skills,
        "priority_groups": details.get("priority_groups", {}),
        "learning_order": details.get("learning_order", []),
        "recommended_skills_to_learn": details.get("recommended_skills_to_learn", []),
        "calculation_explanation": details.get("calculation_explanation", ""),
        "explanation": details.get("explanation", {}),
        "analyzed_at": _iso(row.get("analyzed_at")),
    }


def push_gaps_to_roadmap(user_id: int, analysis_id: int) -> dict[str, Any]:
    """Create Personalized Learning Roadmap milestones in MySQL from an owned skill-gap analysis."""
    detail = get_analysis_detail(user_id, analysis_id)
    gaps = detail.get("learning_order", [])[:5]
    if not gaps:
        return {"added_count": 0, "message": "No skill gaps to add to your roadmap."}

    existing_titles = {
        r["title"].lower()
        for r in execute_query("SELECT title FROM roadmaps WHERE user_id = %s", (user_id,))
    }

    added = 0
    for gap in gaps:
        title = f"Master {gap['skill_name']} for {detail['role_title']}"
        if title.lower() in existing_titles:
            continue
        phase = "Phase 1: Core Skill Gaps" if gap["priority"] == "high" else "Phase 2: Role Enrichment"
        notes = f"{gap['why_it_matters']} Project: {gap['suggested_project']}"
        execute_write(
            """
            INSERT INTO roadmaps (user_id, role_id, phase, title, topic, estimated_hours, priority, is_completed, resource_notes)
            VALUES (%s, %s, %s, %s, %s, %s, %s, FALSE, %s)
            """,
            (
                user_id,
                detail["role_id"],
                phase,
                title[:200],
                gap["skill_name"][:100],
                int(gap["estimated_hours"]),
                gap["priority"],
                notes,
            ),
        )
        added += 1

    return {"added_count": added, "role_title": detail["role_title"]}
