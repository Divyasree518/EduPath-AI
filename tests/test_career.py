"""End-to-end tests for ML-Based Career Recommendation Engine."""

import json
import uuid

import pytest

from backend import create_app
from backend.utils.auth_helpers import clear_revoked_tokens
from database.db import execute_query, execute_write
from ml.inference.career_predictor import (
    METRICS_PATH,
    MODEL_PATH,
    get_career_model_status,
    load_career_model,
    predict_career_probabilities,
)
from ml.training.train_career_model import train_and_evaluate


@pytest.fixture()
def client():
    clear_revoked_tokens()
    app = create_app("testing")
    with app.test_client() as test_client:
        yield test_client
    clear_revoked_tokens()


def _register_student(client, name: str):
    email = f"career_test_{uuid.uuid4().hex[:10]}@edupath.test"
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "CareerPass123",
            "confirm_password": "CareerPass123",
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


def test_model_training_artifact_and_loading():
    if not MODEL_PATH.is_file() or not METRICS_PATH.is_file():
        train_and_evaluate()

    assert MODEL_PATH.is_file()
    assert METRICS_PATH.is_file()

    model = load_career_model()
    assert hasattr(model, "predict_proba")

    status = get_career_model_status()
    assert status["model_available"] is True
    assert status["num_classes"] == 10
    assert status["evaluation_metrics"]["test_accuracy"] >= 0.80

    probs = predict_career_probabilities(
        {
            "skills_text": "Python Scikit-learn Machine Learning Deep Learning TensorFlow PyTorch SQL",
            "skill_count": 7,
            "education_level": 2,
            "experience_years": 1,
            "project_count": 3,
            "cert_count": 1,
        }
    )
    assert len(probs) == 10
    assert probs["Machine Learning Engineer"] > probs["Cybersecurity Analyst"]


def test_career_roles_and_model_status_endpoints(client):
    status_res = client.get("/api/career/model-status")
    assert status_res.status_code == 200
    assert status_res.get_json()["data"]["model_available"] is True

    roles_res = client.get("/api/career/roles")
    assert roles_res.status_code == 200
    roles_data = roles_res.get_json()["data"]
    assert roles_data["total"] >= 10
    titles = {r["title"] for r in roles_data["roles"]}
    for expected in (
        "Python Developer",
        "Java Developer",
        "Full Stack Developer",
        "Data Analyst",
        "Data Scientist",
        "Machine Learning Engineer",
        "AI Engineer",
        "Software Engineer",
        "Cybersecurity Analyst",
        "Cloud Engineer",
    ):
        assert expected in titles

    first_id = roles_data["roles"][0]["id"]
    single_res = client.get(f"/api/career/roles/{first_id}")
    assert single_res.status_code == 200
    assert single_res.get_json()["data"]["role"]["id"] == first_id
    assert len(single_res.get_json()["data"]["role"]["required_skills"]) > 0

    assert client.get("/api/career/roles/999999").status_code == 404


def test_career_recommendations_require_authentication(client):
    assert client.get("/api/career/recommendations").status_code == 401
    assert client.post("/api/career/recommendations", json={}).status_code == 401


def test_empty_profile_returns_honest_empty_recommendations(client):
    student = _register_student(client, "Blank Career Student")
    try:
        get_res = client.get("/api/career/recommendations", headers=student["headers"])
        assert get_res.status_code == 200
        data = get_res.get_json()["data"]
        assert data["profile_empty"] is True
        assert data["recommendations"] == []

        post_res = client.post("/api/career/recommendations", headers=student["headers"], json={})
        assert post_res.status_code == 200
        assert post_res.get_json()["data"]["profile_empty"] is True
        assert post_res.get_json()["data"]["recommendations"] == []
    finally:
        _cleanup_student(student["email"])


def test_recommendation_generation_mysql_persistence_and_isolation(client):
    student_a = _register_student(client, "ML Candidate A")
    student_b = _register_student(client, "Cyber Candidate B")

    try:
        # Populate Student A profile skills + resume record in MySQL
        client.put(
            "/api/dashboard/profile",
            headers=student_a["headers"],
            json={
                "full_name": "ML Candidate A",
                "degree": "B.Tech Artificial Intelligence",
                "semester": "Semester 7",
                "cgpa": 8.75,
                "skills": ["Python", "Scikit-learn", "Machine Learning", "SQL"],
            },
        )
        execute_write(
            """
            INSERT INTO resumes (user_id, file_name, detected_skills, ats_score, analysis_result)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                student_a["user"]["id"],
                "ml_resume.pdf",
                json.dumps(["Python", "TensorFlow", "Deep Learning"]),
                82.0,
                json.dumps(
                    {
                        "extracted": {
                            "programming_languages": ["Python", "SQL"],
                            "frameworks": ["Scikit-learn", "TensorFlow"],
                            "databases": ["MySQL"],
                            "education": ["B.Tech Artificial Intelligence"],
                            "projects": ["Built ML Churn Predictor", "NLP Classifier"],
                            "work_experience": ["ML Intern"],
                            "certifications": ["TensorFlow Developer"],
                        }
                    }
                ),
            ),
        )

        # Populate Student B strictly with Cybersecurity skills
        client.put(
            "/api/dashboard/profile",
            headers=student_b["headers"],
            json={
                "full_name": "Cyber Candidate B",
                "degree": "B.Sc Cybersecurity",
                "semester": "Semester 6",
                "cgpa": 8.40,
                "skills": ["Linux", "Network Security", "Cybersecurity", "SIEM", "Penetration Testing"],
            },
        )

        rec_a_res = client.post(
            "/api/career/recommendations",
            headers=student_a["headers"],
            json={"career_interests": ["Machine Learning"]},
        )
        assert rec_a_res.status_code == 200
        rec_a = rec_a_res.get_json()["data"]
        assert rec_a["profile_empty"] is False
        assert rec_a["persisted"] is True
        assert len(rec_a["recommendations"]) == 5

        top_a = rec_a["recommendations"][0]
        assert top_a["role_title"] in {"Machine Learning Engineer", "Data Scientist", "AI Engineer"}
        assert "ml_confidence_pct" in top_a and "skill_match_pct" in top_a
        assert len(top_a["matching_skills"]) >= 1
        assert isinstance(top_a["missing_skills"], list)
        assert len(top_a["career_explanation"]) > 10

        # Deterministic repeatability check
        rec_a_repeat = client.post(
            "/api/career/recommendations",
            headers=student_a["headers"],
            json={"career_interests": ["Machine Learning"]},
        ).get_json()["data"]
        assert rec_a_repeat["recommendations"][0]["suitability_score"] == top_a["suitability_score"]

        # Verify MySQL predictions persistence for Student A
        saved_a = execute_query(
            "SELECT COUNT(*) AS cnt FROM predictions WHERE user_id = %s AND prediction_type = 'career_fit'",
            (student_a["user"]["id"],),
            fetch_one=True,
        )
        assert saved_a["cnt"] == 5

        # Student B generates recommendations and gets Cybersecurity Analyst at top, completely isolated from Student A
        rec_b = client.post("/api/career/recommendations", headers=student_b["headers"], json={}).get_json()["data"]
        assert rec_b["recommendations"][0]["role_title"] == "Cybersecurity Analyst"

        fetched_a = client.get("/api/career/recommendations", headers=student_a["headers"]).get_json()["data"]
        assert fetched_a["recommendations"][0]["role_title"] != "Cybersecurity Analyst"
    finally:
        _cleanup_student(student_a["email"])
        _cleanup_student(student_b["email"])
