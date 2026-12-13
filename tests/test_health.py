"""Smoke tests for EduPath AI Flask backend foundation."""

import pytest
from backend import create_app


@pytest.fixture()
def client():
    app = create_app("testing")
    with app.test_client() as test_client:
        yield test_client


def test_health_endpoint(client):
    response = client.get("/api/health", headers={"Origin": "http://localhost:5500"})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["status"] == "healthy"
    assert "health" in payload["data"]["blueprints"]
    assert response.headers.get("Access-Control-Allow-Origin") in {"*", "http://localhost:5500"}


@pytest.mark.parametrize(
    "endpoint",
    [
        "/api/resume/status",
        "/api/career/status",
        "/api/performance/status",
        "/api/skill-gap/status",
        "/api/roadmap/status",
        "/api/interview/status",
    ],
)
def test_module_blueprints_registered(client, endpoint):
    response = client.get(endpoint)
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["ml_initialized"] is False


def test_404_returns_json_error(client):
    response = client.get("/api/nonexistent")
    assert response.status_code == 404
    payload = response.get_json()
    assert payload["success"] is False
    assert payload["error"]["code"] == "NOT_FOUND"


def test_405_returns_json_error(client):
    response = client.post("/api/health")
    assert response.status_code == 405
    payload = response.get_json()
    assert payload["success"] is False
    assert payload["error"]["code"] == "METHOD_NOT_ALLOWED"
