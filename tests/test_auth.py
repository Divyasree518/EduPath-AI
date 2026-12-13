"""End-to-end authentication tests against the live MySQL database."""

import uuid
import pytest
from werkzeug.security import check_password_hash

from backend import create_app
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


@pytest.fixture()
def test_email():
    email = f"auth_test_{uuid.uuid4().hex[:10]}@edupath.test"
    yield email
    # Clean up only the synthetic test row created by this test
    execute_write("DELETE FROM users WHERE email = %s", (email,))


def test_registration_persists_hashed_password_in_mysql(client, test_email):
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Priya Nair",
            "email": test_email,
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert response.status_code == 201
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["token"]
    assert payload["data"]["user"]["email"] == test_email
    assert "password_hash" not in payload["data"]["user"]
    assert "password" not in payload["data"]["user"]

    # Verify password is stored hashed (never plain-text) in MySQL
    row = execute_query(
        "SELECT email, password_hash FROM users WHERE email = %s LIMIT 1",
        (test_email,),
        fetch_one=True,
    )
    assert row is not None
    assert row["password_hash"] != "Password123"
    assert check_password_hash(row["password_hash"], "Password123")


def test_duplicate_email_registration_rejected(client, test_email):
    first = client.post(
        "/api/auth/register",
        json={
            "full_name": "First Student",
            "email": test_email,
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/api/auth/register",
        json={
            "full_name": "Second Student",
            "email": test_email,
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert duplicate.status_code == 409
    payload = duplicate.get_json()
    assert payload["success"] is False
    assert payload["error"]["code"] == "EMAIL_ALREADY_EXISTS"


def test_invalid_email_and_mismatch_rejected(client):
    bad_email = client.post(
        "/api/auth/register",
        json={
            "full_name": "Bad Email User",
            "email": "not-an-email",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert bad_email.status_code == 400
    assert bad_email.get_json()["error"]["code"] == "INVALID_EMAIL"

    mismatch = client.post(
        "/api/auth/register",
        json={
            "full_name": "Mismatch User",
            "email": "valid.student@edupath.test",
            "password": "Password123",
            "confirm_password": "DifferentPassword123",
        },
    )
    assert mismatch.status_code == 400
    assert mismatch.get_json()["error"]["code"] == "PASSWORD_MISMATCH"


def test_login_success_and_wrong_password_rejected(client, test_email):
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Rohan Verma",
            "email": test_email,
            "password": "StrongPass99",
            "confirm_password": "StrongPass99",
        },
    )
    assert reg.status_code == 201

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": test_email, "password": "WrongPassword99"},
    )
    assert bad_login.status_code == 401
    assert bad_login.get_json()["error"]["code"] == "INVALID_CREDENTIALS"

    # Valid login returns JWT and safe user object
    good_login = client.post(
        "/api/auth/login",
        json={"email": test_email, "password": "StrongPass99"},
    )
    assert good_login.status_code == 200
    login_data = good_login.get_json()["data"]
    assert login_data["token"]
    assert login_data["token_type"] == "Bearer"
    assert login_data["user"]["email"] == test_email
    assert "password_hash" not in login_data["user"]


def test_token_validation_profile_dashboard_and_logout(client, test_email):
    # Unauthenticated access to protected routes must be rejected
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/dashboard/overview").status_code == 401

    # Invalid token rejected
    bad_token_res = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert bad_token_res.status_code == 401
    assert bad_token_res.get_json()["error"]["code"] == "INVALID_TOKEN"

    # Register and log in
    client.post(
        "/api/auth/register",
        json={
            "full_name": "Ananya Gupta",
            "email": test_email,
            "password": "SecurePass2026",
            "confirm_password": "SecurePass2026",
        },
    )
    login_res = client.post(
        "/api/auth/login",
        json={"email": test_email, "password": "SecurePass2026"},
    )
    token = login_res.get_json()["data"]["token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    # Authenticated profile retrieval (/api/auth/me)
    me_res = client.get("/api/auth/me", headers=auth_headers)
    assert me_res.status_code == 200
    me_user = me_res.get_json()["data"]["user"]
    assert me_user["email"] == test_email
    assert me_user["full_name"] == "Ananya Gupta"
    assert "password_hash" not in me_user

    # Protected dashboard endpoint succeeds with valid JWT
    dash_res = client.get("/api/dashboard/overview", headers=auth_headers)
    assert dash_res.status_code == 200
    dash_data = dash_res.get_json()["data"]
    assert dash_data["user"]["email"] == test_email
    assert "summary" in dash_data
    assert "sections" in dash_data

    # Logout revokes token
    logout_res = client.post("/api/auth/logout", headers=auth_headers)
    assert logout_res.status_code == 200
    assert logout_res.get_json()["data"]["logged_out"] is True

    # Reusing revoked token must fail with 401
    reused_res = client.get("/api/auth/me", headers=auth_headers)
    assert reused_res.status_code == 401
    assert reused_res.get_json()["error"]["code"] == "TOKEN_REVOKED"
