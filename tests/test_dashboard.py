"""End-to-end tests for MySQL-backed Student Dashboard APIs and user data isolation."""

import json
import uuid

import pytest

from backend import create_app
from backend.utils.auth_helpers import clear_revoked_tokens
from database.db import execute_query, execute_write


@pytest.fixture()
def client():
    clear_revoked_tokens()
    app = create_app("testing")
    with app.test_client() as test_client:
        yield test_client
    clear_revoked_tokens()


def _register_and_login(client, full_name: str):
    email = f"dash_test_{uuid.uuid4().hex[:10]}@edupath.test"
    reg_res = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": "DashPassword123",
            "confirm_password": "DashPassword123",
        },
    )
    assert reg_res.status_code == 201
    data = reg_res.get_json()["data"]
    return {
        "user": data["user"],
        "token": data["token"],
        "headers": {"Authorization": f"Bearer {data['token']}"},
        "email": email,
    }


def _cleanup_user(email: str):
    execute_write("DELETE FROM users WHERE email = %s", (email,))


def test_dashboard_endpoints_reject_unauthenticated_requests(client):
    for endpoint in (
        "/api/dashboard/overview",
        "/api/dashboard/profile",
        "/api/dashboard/activity",
        "/api/dashboard/progress",
    ):
        res = client.get(endpoint)
        assert res.status_code == 401
        assert res.get_json()["success"] is False


def test_empty_dashboard_returns_zero_counts_without_fake_data(client):
    student = _register_and_login(client, "Empty State Student")
    try:
        ov_res = client.get("/api/dashboard/overview", headers=student["headers"])
        assert ov_res.status_code == 200
        data = ov_res.get_json()["data"]

        assert data["user"]["full_name"] == "Empty State Student"
        assert data["summary"]["resumes_count"] == 0
        assert data["summary"]["latest_resume_score"] is None
        assert data["summary"]["career_recommendations_count"] == 0
        assert data["summary"]["skill_gaps_count"] == 0
        assert data["summary"]["roadmap_total"] == 0
        assert data["summary"]["roadmap_completed"] == 0
        assert data["summary"]["roadmap_progress_pct"] == 0
        assert data["summary"]["interviews_attempted"] == 0
        assert data["summary"]["interviews_correct"] == 0
        assert data["sections"]["resume_analysis"]["latest"] is None
        assert data["recent_activity"] == []

        act_res = client.get("/api/dashboard/activity", headers=student["headers"])
        assert act_res.status_code == 200
        assert act_res.get_json()["data"]["activities"] == []

        prog_res = client.get("/api/dashboard/progress", headers=student["headers"])
        assert prog_res.status_code == 200
        prog = prog_res.get_json()["data"]
        assert prog["skill_proficiency"]["labels"] == []
        assert prog["academic_predictions"] == []
        assert prog["module_progress"]["latest_resume_score"] is None
    finally:
        _cleanup_user(student["email"])


def test_dashboard_displays_real_mysql_records_and_isolates_students(client):
    student_a = _register_and_login(client, "Student Alpha")
    student_b = _register_and_login(client, "Student Beta")

    role_title = f"Test ML Role {uuid.uuid4().hex[:6]}"
    role_id = None

    try:
        # Ensure a career_role exists for FK references
        role_write = execute_write(
            """
            INSERT INTO career_roles (title, category, description, avg_salary_range, demand_trend)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (role_title, "AI", "Test role for dashboard", "$110k-$140k", "High"),
        )
        role_id = role_write["lastrowid"]
        execute_write(
            "INSERT INTO role_skills (role_id, skill_name, required_level, importance) VALUES (%s, %s, %s, %s)",
            (role_id, "Python", 90, "core"),
        )

        # Update Student A's profile via PUT /api/dashboard/profile
        upd = client.put(
            "/api/dashboard/profile",
            headers=student_a["headers"],
            json={
                "full_name": "Student Alpha Updated",
                "degree": "B.Tech AI & Data Science",
                "semester": "Semester 7",
                "cgpa": 8.95,
                "target_role_id": role_id,
                "skills": ["Python", "Flask", "MySQL"],
            },
        )
        assert upd.status_code == 200
        assert upd.get_json()["data"]["user"]["profile_completion_pct"] == 100

        uid_a = student_a["user"]["id"]

        # Insert real MySQL records ONLY for Student A
        execute_write(
            """
            INSERT INTO resumes (user_id, target_role_id, file_name, detected_skills, missing_skills, ats_score, feedback_summary)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (uid_a, role_id, "alpha_cv.pdf", json.dumps(["Python", "MySQL"]), json.dumps(["Docker"]), 87.5, "Strong ML skills"),
        )
        execute_write(
            """
            INSERT INTO predictions (user_id, prediction_type, current_cgpa, predicted_gpa, placement_probability, risk_level, details)
            VALUES (%s, 'career_fit', %s, %s, %s, 'low', %s)
            """,
            (uid_a, 8.95, None, 91.0, json.dumps({"role_title": role_title, "suitability_score": 91, "summary": "Great fit"})),
        )
        execute_write(
            """
            INSERT INTO predictions (user_id, prediction_type, current_cgpa, predicted_gpa, placement_probability, risk_level)
            VALUES (%s, 'performance', %s, %s, %s, 'low')
            """,
            (uid_a, 8.95, 9.10, 92.0),
        )
        execute_write(
            """
            INSERT INTO skill_gaps (user_id, role_id, skill_name, current_level, target_level, gap_score, priority, estimated_hours)
            VALUES (%s, %s, %s, %s, %s, %s, 'high', %s)
            """,
            (uid_a, role_id, "Docker", 45, 80, 35, 10),
        )
        execute_write(
            """
            INSERT INTO roadmaps (user_id, role_id, phase, title, topic, estimated_hours, priority, is_completed)
            VALUES (%s, %s, 'Phase 1', 'Containerize Flask App', 'Docker', 6, 'high', TRUE),
                   (%s, %s, 'Phase 2', 'Deploy Model', 'MLOps', 8, 'medium', FALSE)
            """,
            (uid_a, role_id, uid_a, role_id),
        )
        execute_write(
            """
            INSERT INTO interviews (user_id, role_id, category, difficulty, question_text, user_answer, score, feedback)
            VALUES (%s, %s, 'Technical ML', 'medium', 'Explain regularization', 'L1/L2 penalties', 85.0, 'Clear answer'),
                   (%s, %s, 'Technical ML', 'hard', 'Explain transformer attention', 'Short answer', 55.0, 'Needs depth')
            """,
            (uid_a, role_id, uid_a, role_id),
        )

        # Verify Student A dashboard overview, profile, activity, and progress
        ov_a = client.get("/api/dashboard/overview", headers=student_a["headers"]).get_json()["data"]
        assert ov_a["user"]["full_name"] == "Student Alpha Updated"
        assert ov_a["summary"]["resumes_count"] == 1
        assert ov_a["summary"]["latest_resume_score"] == 87.5
        assert ov_a["summary"]["career_recommendations_count"] == 1
        assert ov_a["summary"]["skill_gaps_count"] == 1
        assert ov_a["summary"]["roadmap_total"] == 2
        assert ov_a["summary"]["roadmap_completed"] == 1
        assert ov_a["summary"]["roadmap_progress_pct"] == 50
        assert ov_a["summary"]["interviews_attempted"] == 2
        assert ov_a["summary"]["interviews_correct"] == 1
        assert len(ov_a["recent_activity"]) >= 5

        prof_a = client.get("/api/dashboard/profile", headers=student_a["headers"]).get_json()["data"]["user"]
        assert prof_a["email"] == student_a["email"]
        assert "Python" in prof_a["skills"]

        prog_a = client.get("/api/dashboard/progress", headers=student_a["headers"]).get_json()["data"]
        assert prog_a["skill_proficiency"]["labels"] == ["Docker"]
        assert prog_a["skill_proficiency"]["current"] == [45]
        assert prog_a["skill_proficiency"]["target"] == [80]
        assert len(prog_a["academic_predictions"]) == 1
        assert prog_a["academic_predictions"][0]["predicted_gpa"] == 9.1

        # Verify Student B sees ZERO of Student A's data
        ov_b = client.get("/api/dashboard/overview", headers=student_b["headers"]).get_json()["data"]
        assert ov_b["user"]["full_name"] == "Student Beta"
        assert ov_b["summary"]["resumes_count"] == 0
        assert ov_b["summary"]["career_recommendations_count"] == 0
        assert ov_b["summary"]["skill_gaps_count"] == 0
        assert ov_b["summary"]["roadmap_total"] == 0
        assert ov_b["summary"]["interviews_attempted"] == 0
        assert ov_b["recent_activity"] == []
    finally:
        _cleanup_user(student_a["email"])
        _cleanup_user(student_b["email"])
        if role_id is not None:
            execute_write("DELETE FROM career_roles WHERE id = %s", (role_id,))
