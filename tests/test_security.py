"""Security, hardening, and configuration readiness tests for EduPath AI."""

from pathlib import Path
import uuid

import pytest

from backend import create_app
from backend.config import get_config
from backend.utils.rate_limiter import reset_rate_limits
from database.db import execute_write, get_db_connection


@pytest.fixture()
def client():
    reset_rate_limits()
    app = create_app("testing")
    with app.test_client() as test_client:
        yield test_client
    reset_rate_limits()


def test_security_headers_applied_to_api_responses(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "camera=()" in (res.headers.get("Permissions-Policy") or "")
    assert res.headers.get("Cache-Control") == "no-store"


def test_oversized_payload_rejected_with_413_json(client):
    oversized = b"x" * (6 * 1024 * 1024 + 1024)
    res = client.post(
        "/api/auth/login",
        data=oversized,
        content_type="application/json",
    )
    assert res.status_code == 413
    body = res.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_rate_limiter_throttles_login_abuse(monkeypatch):
    reset_rate_limits()
    app = create_app("testing")
    app.config["RATELIMIT_ENABLED"] = True
    app.config["RATELIMIT_ENABLED_IN_TESTING"] = True

    with app.test_client() as test_client:
        # 15 allowed attempts per 60s on login; 16th must trigger 429
        for _ in range(15):
            r = test_client.post(
                "/api/auth/login",
                json={"email": "nobody@example.com", "password": "wrongpassword123"},
            )
            assert r.status_code == 401

        blocked = test_client.post(
            "/api/auth/login",
            json={"email": "nobody@example.com", "password": "wrongpassword123"},
        )
        assert blocked.status_code == 429
        assert blocked.get_json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert int(blocked.headers.get("Retry-After", "0")) >= 1

    reset_rate_limits()


def test_production_config_rejects_weak_secrets_and_wildcard_cors(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "dev-insecure-fallback-change-in-env")
    monkeypatch.setenv("JWT_SECRET_KEY", "short")
    monkeypatch.setenv("CORS_ORIGINS", "https://app.edupath.ai")
    with pytest.raises(ValueError):
        get_config("production")

    monkeypatch.setenv("SECRET_KEY", "a-very-strong-production-flask-secret-key-value-2026")
    monkeypatch.setenv("JWT_SECRET_KEY", "a-very-strong-production-jwt-secret-key-at-least-32-bytes")
    monkeypatch.setenv("CORS_ORIGINS", "*")
    with pytest.raises(ValueError):
        get_config("production")

    monkeypatch.setenv("CORS_ORIGINS", "https://app.edupath.ai,http://127.0.0.1:5500")
    cfg = get_config("production")
    assert cfg.DEBUG is False
    assert cfg.RATELIMIT_ENABLED is True
    assert cfg.CORS_ORIGINS == ["https://app.edupath.ai", "http://127.0.0.1:5500"]

    dev_cfg = get_config("development")
    assert dev_cfg.DEBUG is True
    assert "*" not in dev_cfg.CORS_ORIGINS


def test_wsgi_production_app_disables_debug(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "a-very-strong-production-flask-secret-key-value-2026")
    monkeypatch.setenv("JWT_SECRET_KEY", "a-very-strong-production-jwt-secret-key-at-least-32-bytes")
    monkeypatch.setenv("CORS_ORIGINS", "https://edupath-ai-web.onrender.com,http://127.0.0.1:5500")
    monkeypatch.setenv("PORT", "10000")
    from wsgi import create_production_app

    prod_app = create_production_app()
    assert prod_app.config["DEBUG"] is False
    assert prod_app.config["MAX_CONTENT_LENGTH"] == 6 * 1024 * 1024
    assert prod_app.config["WAITRESS_PORT"] == 10000
    assert prod_app.config["WAITRESS_HOST"] == "0.0.0.0"


def test_render_cloud_configurations(monkeypatch, tmp_path):
    from backend.utils.file_parser import get_upload_root
    from database.db import _get_db_config

    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "render_disk"))
    assert get_upload_root() == tmp_path / "render_disk"

    monkeypatch.setenv("MYSQL_HOST", "cloud-mysql.example.com")
    monkeypatch.setenv("MYSQL_PORT", "25060")
    monkeypatch.setenv("MYSQL_USER", "cloud_user")
    monkeypatch.setenv("MYSQL_PASSWORD", "cloud_pass")
    monkeypatch.setenv("MYSQL_DATABASE", "edupath_ai")
    monkeypatch.setenv("MYSQL_SSL_MODE", "REQUIRED")
    cfg = _get_db_config()
    assert cfg["port"] == 25060
    assert cfg["ssl_disabled"] is False

    render_yaml = (Path(__file__).resolve().parent.parent / "render.yaml").read_text(encoding="utf-8")
    assert "healthCheckPath: /api/health" in render_yaml
    assert "startCommand: python wsgi.py" in render_yaml
    assert "edupath-ai-web" in render_yaml


def test_layout_js_escapes_user_fields():
    layout_js = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "components" / "layout.js").read_text(
        encoding="utf-8"
    )
    assert "function escapeHtml" in layout_js
    assert "${escapeHtml(studentName)}" in layout_js
    assert "${escapeHtml(targetRole)}" in layout_js
    assert "${escapeHtml(authUser ? authUser.email : '')}" in layout_js


def test_mysql_connection_pool_reuses_connections():
    c1 = get_db_connection()
    assert c1.is_connected()
    c1.close()
    c2 = get_db_connection()
    assert c2.is_connected()
    c2.close()
