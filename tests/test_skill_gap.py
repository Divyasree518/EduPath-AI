"""End-to-end tests for AI-Powered Skill Gap Analyzer."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import uuid

import pytest

from backend import create_app
from backend.services.skill_gap_service import _generate_gap_explanation, categorize_skill
from backend.utils.auth_helpers import clear_revoked_tokens
from database.db import execute_query, execute_write


@pytest.fixture()
def app():
    clear_revoked_tokens()
    flask_app = create_app("testing")
    yield flask_app
    clear_revoked_tokens()


@pytest.fixture()
def client(app):
    with app.test_client() as test_client:
        yield test_client


def _register_student(client, name: str):
    email = f"sg_test_{uuid.uuid4().hex[:10]}@edupath.test"
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "SkillPass123",
            "confirm_password": "SkillPass123",
        },
    )
    assert res.status_code == 201
    data = res.get_json()["data"]
    return {
        "user": data["user"],
        "email": email,
        "headers": {"Authorization": f"Bearer {data['token']}"},
    }


def _cleanup_student(email: str):
    execute_write("DELETE FROM users WHERE email = %s", (email,))


def test_skill_categorization_covers_all_eight_categories():
    assert categorize_skill("Python") == "Programming Languages"
    assert categorize_skill("React") == "Frontend Development"
    assert categorize_skill("Flask") == "Backend Development"
    assert categorize_skill("MySQL") == "Databases"
    assert categorize_skill("Scikit-learn") == "AI & Machine Learning"
    assert categorize_skill("Pandas") == "Data Analytics"
    assert categorize_skill("Docker") == "Cloud & DevOps"
    assert categorize_skill("Git") == "Tools and Technologies"


def test_careers_endpoint_returns_categorized_requirements(client):
    res = client.get("/api/skill-gap/careers")
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["total"] >= 10
    first = data["careers"][0]
    assert "essential_skills" in first
    assert "important_skills" in first
    assert "optional_skills" in first
    assert first["total_required_skills"] > 0


def test_skill_gap_endpoints_require_authentication(client):
    assert client.get("/api/skill-gap/skills").status_code == 401
    assert client.post("/api/skill-gap/skills", json={"skill_name": "Python"}).status_code == 401
    assert client.put("/api/skill-gap/skills/1", json={"proficiency_level": 80}).status_code == 401
    assert client.delete("/api/skill-gap/skills/1").status_code == 401
    assert client.post("/api/skill-gap/analyze", json={"role_id": 1}).status_code == 401
    assert client.get("/api/skill-gap/history").status_code == 401
    assert client.get("/api/skill-gap/1").status_code == 401


def test_empty_skill_profile_and_invalid_career_id(client):
    student = _register_student(client, "Empty Skill Student")
    try:
        # Invalid career ID -> 404
        bad_role = client.post("/api/skill-gap/analyze", headers=student["headers"], json={"role_id": 999999})
        assert bad_role.status_code == 404

        # Get Python Developer role_id
        careers = client.get("/api/skill-gap/careers").get_json()["data"]["careers"]
        py_role = next(c for c in careers if c["title"] == "Python Developer")

        # Empty skill profile -> 0.0% match, all required skills missing
        res = client.post(
            "/api/skill-gap/analyze",
            headers=student["headers"],
            json={"role_id": py_role["id"]},
        )
        assert res.status_code == 201
        data = res.get_json()["data"]
        assert data["match_percentage"] == 0.0
        assert data["matched_count"] == 0
        assert data["missing_count"] == py_role["total_required_skills"]
        assert data["existing_skills"] == []
    finally:
        _cleanup_student(student["email"])


def test_multi_source_extraction_match_math_manual_crud_and_isolation(client):
    student_a = _register_student(client, "Skill Gap Student A")
    student_b = _register_student(client, "Skill Gap Student B")

    try:
        # 1. Seed skills across Profile, Resume, and Career Recommendation
        client.put(
            "/api/dashboard/profile",
            headers=student_a["headers"],
            json={
                "full_name": "Skill Gap Student A",
                "degree": "B.Tech CSE",
                "semester": "Sem 6",
                "cgpa": 8.5,
                "skills": ["Python"],
            },
        )
        execute_write(
            "INSERT INTO resumes (user_id, file_name, detected_skills, ats_score) VALUES (%s, %s, %s, %s)",
            (student_a["user"]["id"], "cv.pdf", json.dumps(["Flask", "SQL"]), 80.0),
        )
        execute_write(
            "INSERT INTO predictions (user_id, prediction_type, details) VALUES (%s, 'career_fit', %s)",
            (student_a["user"]["id"], json.dumps({"matching_skills": ["Git"]})),
        )

        skills_res = client.get("/api/skill-gap/skills", headers=student_a["headers"])
        assert skills_res.status_code == 200
        extracted_names = {s["skill_name"] for s in skills_res.get_json()["data"]["skills"]}
        assert {"Python", "Flask", "SQL", "Git"}.issubset(extracted_names)

        # 2. Manual skill CRUD + validation
        bad_prof = client.post(
            "/api/skill-gap/skills",
            headers=student_a["headers"],
            json={"skill_name": "REST APIs", "proficiency_level": 150},
        )
        assert bad_prof.status_code == 400

        add_res = client.post(
            "/api/skill-gap/skills",
            headers=student_a["headers"],
            json={"skill_name": "REST APIs", "proficiency_level": 41},
        )
        assert add_res.status_code == 201
        rest_skill_id = add_res.get_json()["data"]["skill"]["id"]

        # Duplicate rejected
        dup_res = client.post(
            "/api/skill-gap/skills",
            headers=student_a["headers"],
            json={"skill_name": "REST APIs"},
        )
        assert dup_res.status_code == 409

        # Edit manual skill proficiency (41 -> 50, still below Python Developer's 82 -> partial match!)
        upd_res = client.put(
            f"/api/skill-gap/skills/{rest_skill_id}",
            headers=student_a["headers"],
            json={"proficiency_level": 50},
        )
        assert upd_res.status_code == 200
        assert upd_res.get_json()["data"]["skill"]["proficiency_level"] == 50

        # 3. Analyze against Python Developer (6 required: Python, Flask, Django, SQL, REST APIs(82), Git)
        # Student A has Python(1.0), Flask(1.0), SQL(1.0), Git(1.0), REST APIs(50/82=0.61), missing Django(0.0)
        # Expected match % = round((4.61 / 6) * 100, 1) = 76.8%
        careers = client.get("/api/skill-gap/careers").get_json()["data"]["careers"]
        py_role = next(c for c in careers if c["title"] == "Python Developer")

        an_res = client.post(
            "/api/skill-gap/analyze",
            headers=student_a["headers"],
            json={"role_id": py_role["id"]},
        )
        assert an_res.status_code == 201
        analysis = an_res.get_json()["data"]
        assert analysis["total_required_skills"] == 6
        assert analysis["matched_count"] == 4
        assert analysis["partially_matched_count"] == 1
        assert analysis["missing_count"] == 1
        assert analysis["missing_skills"][0]["skill_name"] == "Django"
        assert analysis["match_percentage"] == 76.8
        assert len(analysis["learning_order"]) >= 1

        # Verify persistence in both skill_gap_analyses and skill_gaps
        hist_a = client.get("/api/skill-gap/history", headers=student_a["headers"]).get_json()["data"]
        assert hist_a["total"] == 1
        analysis_id = hist_a["analyses"][0]["id"]
        assert client.get(f"/api/skill-gap/{analysis_id}", headers=student_a["headers"]).status_code == 200

        sg_rows = execute_query(
            "SELECT COUNT(*) AS cnt FROM skill_gaps WHERE user_id = %s AND role_id = %s",
            (student_a["user"]["id"], py_role["id"]),
            fetch_one=True,
        )
        assert sg_rows["cnt"] == 6

        # Push gaps to roadmap
        push_res = client.post(
            "/api/skill-gap/push-to-roadmap",
            headers=student_a["headers"],
            json={"analysis_id": analysis_id},
        )
        assert push_res.status_code == 200
        assert push_res.get_json()["data"]["added_count"] >= 1

        # Student B isolation checks
        assert client.get("/api/skill-gap/history", headers=student_b["headers"]).get_json()["data"]["total"] == 0
        assert client.get(f"/api/skill-gap/{analysis_id}", headers=student_b["headers"]).status_code == 404
        assert client.put(f"/api/skill-gap/skills/{rest_skill_id}", headers=student_b["headers"], json={"proficiency_level": 90}).status_code == 404
        assert client.delete(f"/api/skill-gap/skills/{rest_skill_id}", headers=student_b["headers"]).status_code == 404

        # Student A deletes own manual skill
        assert client.delete(f"/api/skill-gap/skills/{rest_skill_id}", headers=student_a["headers"]).status_code == 200
    finally:
        _cleanup_student(student_a["email"])
        _cleanup_student(student_b["email"])


def test_skill_gap_gemini_explanation_and_fallback(app):
    matched = [{"skill_name": "Python"}]
    missing = [{"skill_name": "Docker"}]

    with app.app_context():
        app.config["GEMINI_API_KEY"] = ""
        rule = _generate_gap_explanation("Cloud Engineer", 50.0, matched, [], missing)
        assert rule["source"] == "rule_based"
        assert rule["gemini_used"] is False
        assert "Docker" in rule["overview_summary"]

        app.config["GEMINI_API_KEY"] = "test-key"
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = SimpleNamespace(
            text=json.dumps({"overview_summary": "Focus on Docker containerization next."})
        )
        with patch("google.genai.Client", return_value=mock_client):
            ai = _generate_gap_explanation("Cloud Engineer", 50.0, matched, [], missing)
        assert ai["source"] == "gemini"
        assert ai["gemini_used"] is True
        assert "Docker" in ai["overview_summary"]
        assert mock_client.models.generate_content.call_args.kwargs["model"] == "gemini-3.5-flash-lite"
