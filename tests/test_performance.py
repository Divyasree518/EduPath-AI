"""End-to-end tests for ML-Based Student Performance Prediction."""

import uuid

import pytest

from backend import create_app
from backend.utils.auth_helpers import clear_revoked_tokens
from database.db import execute_query, execute_write
from ml.inference.performance_predictor import (
    METRICS_PATH,
    MODEL_PATH,
    get_performance_model_status,
    load_performance_model,
)
from ml.training.train_performance_model import train_and_evaluate_performance


@pytest.fixture()
def client():
    clear_revoked_tokens()
    app = create_app("testing")
    with app.test_client() as test_client:
        yield test_client
    clear_revoked_tokens()


def _register_student(client, name: str):
    email = f"perf_test_{uuid.uuid4().hex[:10]}@edupath.test"
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "PerfPass123",
            "confirm_password": "PerfPass123",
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


def test_performance_model_artifact_evaluation_and_loading(client):
    if not MODEL_PATH.is_file() or not METRICS_PATH.is_file():
        train_and_evaluate_performance()

    assert MODEL_PATH.is_file()
    assert METRICS_PATH.is_file()

    model = load_performance_model()
    assert hasattr(model, "predict")

    status = get_performance_model_status()
    assert status["model_available"] is True
    assert status["evaluation_metrics"]["r2_score"] > 0.70
    assert "LinearRegression" in status["candidate_comparison"]
    assert "RandomForestRegressor" in status["candidate_comparison"]
    assert "GradientBoostingRegressor" in status["candidate_comparison"]

    res = client.get("/api/performance/model-status")
    assert res.status_code == 200
    assert res.get_json()["data"]["model_available"] is True


def test_performance_endpoints_require_authentication(client):
    assert client.post("/api/performance/predict", json={}).status_code == 401
    assert client.get("/api/performance/history").status_code == 401
    assert client.get("/api/performance/1").status_code == 401


def test_valid_prediction_missing_optional_values_and_determinism(client):
    student = _register_student(client, "Academic Student A")
    try:
        # Full inputs including subject_marks list
        full_payload = {
            "previous_cgpa": 8.6,
            "previous_semester_gpa": 8.8,
            "subject_marks": [88, 84, 90, 86],
            "attendance_pct": 92,
            "assignment_completion_pct": 95,
            "internal_marks_pct": 89,
            "weekly_study_hours": 22,
        }
        res1 = client.post("/api/performance/predict", headers=student["headers"], json=full_payload)
        assert res1.status_code == 201
        p1 = res1.get_json()["data"]
        assert 75.0 <= p1["predicted_score"] <= 100.0
        assert p1["risk_level"] == "low"
        assert p1["performance_category"] in {"Distinction / Honors", "First Class / High Performing"}
        assert len(p1["important_factors"]) == 7
        assert "estimate" in p1["estimate_disclaimer"].lower()

        # Repeat with same payload -> exact deterministic score
        res2 = client.post("/api/performance/predict", headers=student["headers"], json=full_payload)
        assert res2.status_code == 201
        assert res2.get_json()["data"]["predicted_score"] == p1["predicted_score"]

        # Omit optional fields (previous_cgpa, previous_semester_gpa, subject_marks) -> handled via SimpleImputer without inventing values
        sparse_payload = {
            "attendance_pct": 62,
            "assignment_completion_pct": 58,
            "internal_marks_pct": 52,
            "weekly_study_hours": 7,
        }
        res_sparse = client.post("/api/performance/predict", headers=student["headers"], json=sparse_payload)
        assert res_sparse.status_code == 201
        ps = res_sparse.get_json()["data"]
        assert ps["input_features"]["previous_cgpa"] is None
        assert ps["input_features"]["subject_marks_avg"] is None
        assert ps["risk_level"] == "high"
        assert ps["predicted_score"] < p1["predicted_score"]
        assert len(ps["improvement_areas"]) >= 2
    finally:
        _cleanup_student(student["email"])


def test_invalid_inputs_rejected_with_400(client):
    student = _register_student(client, "Validation Student")
    try:
        # Missing required fields
        r1 = client.post("/api/performance/predict", headers=student["headers"], json={"previous_cgpa": 8.0})
        assert r1.status_code == 400
        assert r1.get_json()["error"]["code"] == "VALIDATION_ERROR"

        # Out-of-range CGPA
        r2 = client.post(
            "/api/performance/predict",
            headers=student["headers"],
            json={
                "previous_cgpa": 12.5,
                "attendance_pct": 85,
                "assignment_completion_pct": 85,
                "internal_marks_pct": 80,
                "weekly_study_hours": 15,
            },
        )
        assert r2.status_code == 400

        # Non-numeric subject marks
        r3 = client.post(
            "/api/performance/predict",
            headers=student["headers"],
            json={
                "subject_marks": ["abc", 90],
                "attendance_pct": 85,
                "assignment_completion_pct": 85,
                "internal_marks_pct": 80,
                "weekly_study_hours": 15,
            },
        )
        assert r3.status_code == 400
    finally:
        _cleanup_student(student["email"])


def test_prediction_persistence_history_and_student_isolation(client):
    student_a = _register_student(client, "Perf Student A")
    student_b = _register_student(client, "Perf Student B")

    try:
        res_a = client.post(
            "/api/performance/predict",
            headers=student_a["headers"],
            json={
                "previous_cgpa": 8.4,
                "attendance_pct": 88,
                "assignment_completion_pct": 90,
                "internal_marks_pct": 82,
                "weekly_study_hours": 18,
            },
        )
        assert res_a.status_code == 201
        pred_id = res_a.get_json()["data"]["id"]

        # Verify MySQL storage
        row = execute_query(
            "SELECT user_id, prediction_type, predicted_gpa, risk_level FROM predictions WHERE id = %s",
            (pred_id,),
            fetch_one=True,
        )
        assert row is not None
        assert int(row["user_id"]) == student_a["user"]["id"]
        assert row["prediction_type"] == "performance"

        # Student A retrieves own history & detail
        hist_a = client.get("/api/performance/history", headers=student_a["headers"]).get_json()["data"]
        assert hist_a["total"] == 1
        assert hist_a["predictions"][0]["id"] == pred_id
        assert client.get(f"/api/performance/{pred_id}", headers=student_a["headers"]).status_code == 200

        # Student B cannot see Student A's prediction
        hist_b = client.get("/api/performance/history", headers=student_b["headers"]).get_json()["data"]
        assert hist_b["total"] == 0
        assert client.get(f"/api/performance/{pred_id}", headers=student_b["headers"]).status_code == 404
    finally:
        _cleanup_student(student_a["email"])
        _cleanup_student(student_b["email"])
