"""Tests for MySQL database configuration, error handling, schema, and /api/db/health."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import mysql.connector
import pytest

from backend import create_app
from database.db import (
    DatabaseError,
    EXPECTED_TABLES,
    _get_db_config,
    check_db_health,
    execute_query,
    execute_write,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def client():
    app = create_app("testing")
    with app.test_client() as test_client:
        yield test_client


def test_db_config_reads_environment_variables(monkeypatch):
    monkeypatch.setenv("MYSQL_HOST", "db.internal")
    monkeypatch.setenv("MYSQL_PORT", "3307")
    monkeypatch.setenv("MYSQL_USER", "edupath_user")
    monkeypatch.setenv("MYSQL_PASSWORD", "test_secret_value")
    monkeypatch.setenv("MYSQL_DATABASE", "edupath_test")

    cfg = _get_db_config()
    assert cfg["host"] == "db.internal"
    assert cfg["port"] == 3307
    assert cfg["user"] == "edupath_user"
    assert cfg["password"] == "test_secret_value"
    assert cfg["database"] == "edupath_test"


def test_db_config_invalid_port_raises_database_error(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "not_a_port")
    with pytest.raises(DatabaseError) as exc_info:
        _get_db_config()
    assert exc_info.value.status_code == 500


def test_execute_query_uses_parameterized_execution():
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [{"id": 1, "title": "Machine Learning Engineer"}]
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cursor

    with patch("database.db.get_db_connection", return_value=mock_conn):
        rows = execute_query("SELECT id, title FROM career_roles WHERE category = %s", ("Artificial Intelligence",))

    mock_cursor.execute.assert_called_once_with(
        "SELECT id, title FROM career_roles WHERE category = %s",
        ("Artificial Intelligence",),
    )
    assert len(rows) == 1
    mock_cursor.close.assert_called_once()
    mock_conn.close.assert_called_once()


def test_execute_write_commits_and_rolls_back_on_error():
    mock_cursor = MagicMock()
    mock_cursor.lastrowid = 42
    mock_cursor.rowcount = 1
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cursor

    with patch("database.db.get_db_connection", return_value=mock_conn):
        result = execute_write("INSERT INTO users (full_name, email) VALUES (%s, %s)", ("Test User", "t@example.com"))

    assert result == {"lastrowid": 42, "rowcount": 1}
    mock_conn.commit.assert_called_once()

    # Verify rollback on MySQL error
    mock_cursor_err = MagicMock()
    mock_cursor_err.execute.side_effect = mysql.connector.Error(msg="Duplicate entry", errno=1062)
    mock_conn_err = MagicMock()
    mock_conn_err.cursor.return_value = mock_cursor_err

    with patch("database.db.get_db_connection", return_value=mock_conn_err):
        with pytest.raises(DatabaseError):
            execute_write("INSERT INTO users (full_name, email) VALUES (%s, %s)", ("Test User", "t@example.com"))

    mock_conn_err.rollback.assert_called_once()


def test_check_db_health_reports_schema_tables(monkeypatch):
    monkeypatch.setenv("MYSQL_DATABASE", "edupath_ai")
    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = {"ping_ok": 1, "active_db": "edupath_ai", "mysql_version": "8.0.46"}
    mock_cursor.fetchall.return_value = [{"table_name": t} for t in EXPECTED_TABLES]
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cursor

    with patch("database.db.get_db_connection", return_value=mock_conn):
        health = check_db_health()

    assert health["connected"] is True
    assert health["schema_ready"] is True
    assert health["present_tables_count"] == len(EXPECTED_TABLES)
    assert health["missing_tables"] == []


def test_db_health_endpoint_success(client):
    sample_health = {
        "connected": True,
        "host": "localhost",
        "port": 3306,
        "database": "edupath_ai",
        "mysql_version": "8.0.46",
        "expected_tables_count": 8,
        "present_tables_count": 8,
        "present_tables": list(EXPECTED_TABLES),
        "missing_tables": [],
        "schema_ready": True,
    }
    with patch("backend.routes.health_routes.check_db_health", return_value=sample_health):
        response = client.get("/api/db/health")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["connected"] is True
    assert payload["data"]["schema_ready"] is True


def test_db_health_endpoint_connection_error(client):
    with patch(
        "backend.routes.health_routes.check_db_health",
        side_effect=DatabaseError("Unable to connect to MySQL database 'edupath_ai'"),
    ):
        response = client.get("/api/db/health")

    assert response.status_code == 503
    payload = response.get_json()
    assert payload["success"] is False
    assert payload["error"]["code"] == "DATABASE_CONNECTION_ERROR"


def test_schema_and_seed_sql_contain_required_definitions():
    schema_sql = (PROJECT_ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
    seed_sql = (PROJECT_ROOT / "database" / "seed.sql").read_text(encoding="utf-8")

    for table in EXPECTED_TABLES:
        assert f"CREATE TABLE IF NOT EXISTS {table}" in schema_sql
    assert "PRIMARY KEY" in schema_sql
    assert "FOREIGN KEY" in schema_sql
    assert "INSERT INTO career_roles" in seed_sql
    assert "INSERT INTO role_skills" in seed_sql


def test_db_config_missing_credentials_raises_config_error(monkeypatch):
    monkeypatch.setenv("MYSQL_USER", "")
    monkeypatch.setenv("MYSQL_PASSWORD", "")
    with pytest.raises(DatabaseError) as exc_info:
        _get_db_config()
    assert exc_info.value.code == "DATABASE_CONFIG_ERROR"
    assert exc_info.value.status_code == 500


@pytest.mark.parametrize(
    ("errno", "expected_code"),
    [
        (1045, "DATABASE_AUTH_ERROR"),
        (1049, "DATABASE_NOT_FOUND"),
        (2003, "DATABASE_CONNECTION_ERROR"),
    ],
)
def test_mysql_connect_error_mapping_hides_password(monkeypatch, errno, expected_code):
    secret = "SuperSecretPasswordShouldNotLeak"
    monkeypatch.setenv("MYSQL_HOST", "127.0.0.1")
    monkeypatch.setenv("MYSQL_PORT", "3306")
    monkeypatch.setenv("MYSQL_USER", "edupath_app1")
    monkeypatch.setenv("MYSQL_PASSWORD", secret)
    monkeypatch.setenv("MYSQL_DATABASE", "edupath_ai")

    with patch("database.db.mysql.connector.connect", side_effect=mysql.connector.Error(msg="fail", errno=errno)):
        with pytest.raises(DatabaseError) as exc_info:
            from database.db import get_db_connection

            get_db_connection()

    assert exc_info.value.code == expected_code
    assert secret not in exc_info.value.message
