"""End-to-end tests for Personalized AI Learning Roadmap Generator."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import uuid

import pytest

from backend import create_app
from backend.services.roadmap_service import _generate_with_gemini_or_fallback, _validate_ai_roadmap_payload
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
    email = f"rm_test_{uuid.uuid4().hex[:10]}@edupath.test"
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "RoadmapPass123",
            "confirm_password": "RoadmapPass123",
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


def test_roadmap_model_status_and_auth_guards(client):
    ms = client.get("/api/roadmap/model-status")
    assert ms.status_code == 200
    assert ms.get_json()["data"]["engine_ready"] is True
    assert "AI Engineer" in ms.get_json()["data"]["supported_careers"]

    assert client.post("/api/roadmap/generate", json={}).status_code == 401
    assert client.get("/api/roadmap/current").status_code == 401
    assert client.get("/api/roadmap/history").status_code == 401
    assert client.get("/api/roadmap/1").status_code == 401
    assert client.put("/api/roadmap/1/tasks/1", json={"status": "completed"}).status_code == 401
    assert client.get("/api/roadmap/1/progress").status_code == 401
    assert client.post("/api/roadmap/1/milestones", json={"title": "Test"}).status_code == 401


def test_invalid_roadmap_inputs_rejected(client):
    student = _register_student(client, "Invalid Input Student")
    try:
        # Unrealistic daily study hours (> 8)
        r1 = client.post(
            "/api/roadmap/generate",
            headers=student["headers"],
            json={"daily_study_hours": 14, "weekly_study_days": 5, "duration_weeks": 8},
        )
        assert r1.status_code == 400

        # Invalid weekly days
        r2 = client.post(
            "/api/roadmap/generate",
            headers=student["headers"],
            json={"daily_study_hours": 2, "weekly_study_days": 9, "duration_weeks": 8},
        )
        assert r2.status_code == 400

        # Past target completion date
        r3 = client.post(
            "/api/roadmap/generate",
            headers=student["headers"],
            json={"daily_study_hours": 2, "weekly_study_days": 5, "duration_weeks": 8, "target_completion_date": "2020-01-01"},
        )
        assert r3.status_code == 400

        # Nonexistent career role
        r4 = client.post(
            "/api/roadmap/generate",
            headers=student["headers"],
            json={"target_role_id": 999999, "daily_study_hours": 2, "weekly_study_days": 5, "duration_weeks": 6},
        )
        assert r4.status_code == 404
    finally:
        _cleanup_student(student["email"])


def test_roadmap_generation_skill_gap_integration_progress_milestones_and_isolation(client):
    client.application.config["GEMINI_API_KEY"] = ""
    student_a = _register_student(client, "Roadmap Student A")
    student_b = _register_student(client, "Roadmap Student B")

    try:
        # Empty current check before any roadmap generated
        cur_empty = client.get("/api/roadmap/current", headers=student_a["headers"]).get_json()["data"]
        assert cur_empty["has_roadmap"] is False
        assert cur_empty["roadmap"] is None

        # Give Student A existing Python skill & run Skill Gap Analysis for Machine Learning Engineer
        client.post("/api/skill-gap/skills", headers=student_a["headers"], json={"skill_name": "Python"})
        roles = client.get("/api/career/roles").get_json()["data"]["roles"]
        ml_role = next(r for r in roles if r["title"] == "Machine Learning Engineer")
        py_role = next(r for r in roles if r["title"] == "Python Developer")

        client.post("/api/skill-gap/analyze", headers=student_a["headers"], json={"role_id": ml_role["id"]})

        # Generate Roadmap #1 (Machine Learning Engineer)
        gen1_res = client.post(
            "/api/roadmap/generate",
            headers=student_a["headers"],
            json={
                "target_role_id": ml_role["id"],
                "proficiency_level": "beginner",
                "daily_study_hours": 2.5,
                "weekly_study_days": 5,
                "duration_weeks": 8,
                "learning_goals": "Build end-to-end ML portfolio",
            },
        )
        assert gen1_res.status_code == 201
        rm1 = gen1_res.get_json()["data"]
        rm1_id = rm1["id"]

        assert rm1["target_career"] == "Machine Learning Engineer"
        assert len(rm1["weekly_schedule"]) == 8
        assert any(w["revision_block"] for w in rm1["weekly_schedule"])
        assert {t["level_number"] for t in rm1["tasks"]} == {1, 2, 3, 4}
        assert len(rm1["milestones"]) == 4

        # Verify Skill Gap prioritization: Python (owned) is 'low', missing Scikit-learn is 'high'
        py_task = next(t for t in rm1["tasks"] if t["skill_name"] == "Python")
        sk_task = next(t for t in rm1["tasks"] if t["skill_name"] == "Scikit-learn")
        assert py_task["priority"] == "low"
        assert sk_task["priority"] == "high"
        assert len(sk_task["learning_objectives"]) >= 1
        assert len(sk_task["practical_exercises"]) >= 1
        assert sk_task["completion_criteria"]

        # Complete all Level 1 tasks -> verifies real progress % & auto-achievement of Level 1 Milestone
        lvl1_tasks = [t for t in rm1["tasks"] if t["level_number"] == 1]
        for t in lvl1_tasks:
            upd = client.put(
                f"/api/roadmap/{rm1_id}/tasks/{t['id']}",
                headers=student_a["headers"],
                json={"status": "completed"},
            )
            assert upd.status_code == 200

        prog_res = client.get(f"/api/roadmap/{rm1_id}/progress", headers=student_a["headers"])
        assert prog_res.status_code == 200
        prog_data = prog_res.get_json()["data"]
        assert prog_data["progress"]["completed_tasks"] == len(lvl1_tasks)
        assert prog_data["progress"]["completion_percentage"] > 0
        lvl1_ms = next(m for m in prog_data["milestones"] if "Level 1" in m["title"])
        assert lvl1_ms["is_achieved"] is True

        # Add custom milestone
        ms_res = client.post(
            f"/api/roadmap/{rm1_id}/milestones",
            headers=student_a["headers"],
            json={"title": "Publish Capstone Repo", "target_week": 8, "description": "Push final code"},
        )
        assert ms_res.status_code == 201
        assert len(ms_res.get_json()["data"]["milestones"]) == 5

        # Generate Roadmap #2 -> confirms older Roadmap #1 is preserved in history!
        gen2_res = client.post(
            "/api/roadmap/generate",
            headers=student_a["headers"],
            json={"target_role_id": py_role["id"], "daily_study_hours": 2, "weekly_study_days": 4, "duration_weeks": 6},
        )
        assert gen2_res.status_code == 201

        hist = client.get("/api/roadmap/history", headers=student_a["headers"]).get_json()["data"]
        assert hist["total"] == 2
        assert {r["id"] for r in hist["roadmaps"]} == {rm1_id, gen2_res.get_json()["data"]["id"]}

        # Student B isolation checks
        assert client.get("/api/roadmap/history", headers=student_b["headers"]).get_json()["data"]["total"] == 0
        assert client.get(f"/api/roadmap/{rm1_id}", headers=student_b["headers"]).status_code == 404
        assert client.put(
            f"/api/roadmap/{rm1_id}/tasks/{lvl1_tasks[0]['id']}",
            headers=student_b["headers"],
            json={"status": "pending"},
        ).status_code == 404
        assert client.post(
            f"/api/roadmap/{rm1_id}/milestones",
            headers=student_b["headers"],
            json={"title": "Unauthorized", "target_week": 1},
        ).status_code == 404
    finally:
        _cleanup_student(student_a["email"])
        _cleanup_student(student_b["email"])


def test_gemini_roadmap_validation_and_fallback(app):
    # Invalid payload missing Level 4 rejected by validator
    invalid_ai = {"roadmap_summary": "Summary", "tasks": [{"level_number": 1, "skill_name": "Python"}]}
    assert _validate_ai_roadmap_payload(invalid_ai) is None

    # Valid AI payload passes validation and strips any URLs
    valid_ai = {
        "roadmap_summary": "Tailored roadmap for Python Developer.",
        "tasks": [
            {
                "level_number": lvl,
                "skill_name": f"Skill L{lvl}",
                "description": f"Learn at https://fake-course.example.com/path L{lvl}",
                "priority": "high",
                "estimated_hours": 5,
                "learning_objectives": ["Understand fundamentals"],
                "prerequisites": ["None"],
                "practical_exercises": ["Build module"],
                "project_suggestion": "CLI tool",
                "completion_criteria": "Passes unit tests",
            }
            for lvl in (1, 2, 3, 4)
        ],
    }
    validated = _validate_ai_roadmap_payload(valid_ai)
    assert validated is not None
    assert "https://" not in validated[1][0]["description"]

    ctx = {
        "role_title": "Python Developer",
        "required_skills": ["Python", "Flask", "SQL"],
        "existing_skills": ["Python"],
        "owned_map": {"python": {"skill_name": "Python"}},
        "missing_skills": ["Flask", "SQL"],
    }

    with app.app_context():
        app.config["GEMINI_API_KEY"] = ""
        _, _, src_rule = _generate_with_gemini_or_fallback(ctx, "beginner", "Backend API", 6)
        assert src_rule == "rule_based"

        app.config["GEMINI_API_KEY"] = "test-gemini-key"
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = SimpleNamespace(text=json.dumps(valid_ai))
        with patch("google.genai.Client", return_value=mock_client):
            summary, tasks, src_ai = _generate_with_gemini_or_fallback(ctx, "beginner", "Backend API", 6)
        assert src_ai == "gemini"
        assert len(tasks) == 4
        assert mock_client.models.generate_content.call_args.kwargs["model"] == "gemini-3.5-flash-lite"
