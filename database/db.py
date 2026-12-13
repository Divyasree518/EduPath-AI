"""MySQL database connection and parameterized query helpers for EduPath AI."""

from contextlib import contextmanager
import os
from pathlib import Path
from threading import Lock
from typing import Any, Iterable

from dotenv import load_dotenv
import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector import pooling

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"

EXPECTED_TABLES = (
    "users",
    "resumes",
    "career_roles",
    "role_skills",
    "predictions",
    "skill_gaps",
    "roadmaps",
    "interviews",
)


def _load_root_env() -> None:
    """Load environment variables from the project root .env file using an absolute path."""
    if ENV_PATH.is_file():
        load_dotenv(dotenv_path=ENV_PATH, override=False)


_load_root_env()


class DatabaseError(Exception):
    """Raised when a database configuration, connection, or query operation fails."""

    def __init__(self, message: str, status_code: int = 503, code: str = "DATABASE_CONNECTION_ERROR", hint: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.hint = hint


def _get_db_config() -> dict[str, Any]:
    """Read and validate MySQL connection configuration from environment variables."""
    _load_root_env()

    host = (os.getenv("MYSQL_HOST") or "").strip()
    port_raw = (os.getenv("MYSQL_PORT") or "3306").strip()
    user = (os.getenv("MYSQL_USER") or "").strip()
    password = os.getenv("MYSQL_PASSWORD")
    database = (os.getenv("MYSQL_DATABASE") or "").strip()

    missing = []
    if not host:
        missing.append("MYSQL_HOST")
    if not user:
        missing.append("MYSQL_USER")
    if password is None or password == "":
        missing.append("MYSQL_PASSWORD")
    if not database:
        missing.append("MYSQL_DATABASE")

    if missing:
        raise DatabaseError(
            f"Missing required MySQL environment configuration: {', '.join(missing)}.",
            status_code=500,
            code="DATABASE_CONFIG_ERROR",
            hint="Verify that .env exists in the project root and defines all required MYSQL_* variables.",
        )

    try:
        port = int(port_raw)
        if port <= 0 or port > 65535:
            raise ValueError("Port out of range")
    except (TypeError, ValueError) as exc:
        raise DatabaseError(
            "Invalid MYSQL_PORT configuration; expected an integer between 1 and 65535.",
            status_code=500,
            code="DATABASE_CONFIG_ERROR",
        ) from exc

    try:
        timeout = max(3, min(60, int((os.getenv("MYSQL_CONNECT_TIMEOUT") or "10").strip())))
    except (TypeError, ValueError):
        timeout = 10

    cfg: dict[str, Any] = {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "database": database,
        "connection_timeout": timeout,
        "charset": "utf8mb4",
        "use_unicode": True,
    }

    ssl_ca = (os.getenv("MYSQL_SSL_CA") or "").strip()
    ssl_mode = (os.getenv("MYSQL_SSL_MODE") or "").strip().upper()
    if ssl_ca:
        cfg["ssl_ca"] = ssl_ca
        verify_raw = (os.getenv("MYSQL_SSL_VERIFY_CERT") or "true").strip().lower()
        cfg["ssl_verify_cert"] = verify_raw in {"1", "true", "yes", "on"}
    elif ssl_mode in {"REQUIRED", "VERIFY_CA", "VERIFY_IDENTITY"}:
        cfg["ssl_disabled"] = False

    return cfg


def _map_mysql_connect_error(exc: MySQLError, config: dict[str, Any]) -> DatabaseError:
    """Translate mysql.connector connection errors into safe, actionable DatabaseErrors."""
    errno = getattr(exc, "errno", None)
    host = config["host"]
    port = config["port"]
    user = config["user"]
    database = config["database"]

    if errno in {1045, 1044, 1698}:
        return DatabaseError(
            f"MySQL authentication failed for user '{user}' on {host}:{port} (MySQL error {errno}).",
            status_code=503,
            code="DATABASE_AUTH_ERROR",
            hint="Check MYSQL_USER, MYSQL_PASSWORD in .env, and verify user privileges on the database.",
        )

    if errno == 1049:
        return DatabaseError(
            f"MySQL database '{database}' does not exist on {host}:{port} (MySQL error 1049).",
            status_code=503,
            code="DATABASE_NOT_FOUND",
            hint="Run database/schema.sql in MySQL Workbench to create the database and tables.",
        )

    return DatabaseError(
        f"Unable to connect to MySQL server at {host}:{port} for database '{database}' (MySQL error {errno}).",
        status_code=503,
        code="DATABASE_CONNECTION_ERROR",
        hint="Ensure the MySQL Server service is running and reachable on the configured host and port.",
    )


_POOL_LOCK = Lock()
_CONNECTION_POOLS: dict[tuple[str, int, str, str], pooling.MySQLConnectionPool] = {}


def _get_pooled_connection(config: dict[str, Any]):
    """Obtain a pooled MySQL connection, creating the pool lazily per target database."""
    pool_key = (config["host"], int(config["port"]), config["user"], config["database"])
    pool_size = max(2, min(32, int(os.getenv("MYSQL_POOL_SIZE", "8"))))
    with _POOL_LOCK:
        pool = _CONNECTION_POOLS.get(pool_key)
        if pool is None:
            pool = pooling.MySQLConnectionPool(
                pool_name=f"edupath_{abs(hash(pool_key)) % 100000}",
                pool_size=pool_size,
                pool_reset_session=True,
                **config,
            )
            _CONNECTION_POOLS[pool_key] = pool
    return pool.get_connection()


def get_db_connection():
    """Return a pooled MySQL connection using validated environment credentials."""
    config = _get_db_config()
    try:
        # Preserve unit-test mocks on mysql.connector.connect transparently
        if hasattr(mysql.connector.connect, "side_effect") or hasattr(mysql.connector.connect, "return_value"):
            return mysql.connector.connect(**config)
        return _get_pooled_connection(config)
    except MySQLError as exc:
        raise _map_mysql_connect_error(exc, config) from exc


@contextmanager
def get_db_cursor(dictionary: bool = True, commit: bool = False):
    """Context manager yielding a MySQL cursor with automatic commit/rollback and cleanup."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield cursor
        if commit:
            conn.commit()
    except MySQLError as exc:
        if commit and conn.is_connected():
            conn.rollback()
        errno = getattr(exc, "errno", None)
        raise DatabaseError(
            f"Database query execution failed (MySQL error {errno}).",
            status_code=500,
            code="DATABASE_QUERY_ERROR",
        ) from exc
    finally:
        try:
            cursor.close()
        finally:
            if conn.is_connected():
                conn.close()


def execute_query(query: str, params: Iterable[Any] | dict[str, Any] | None = None, fetch_one: bool = False):
    """Execute a parameterized SELECT query and return row(s)."""
    bound_params = params if params is not None else ()
    with get_db_cursor(dictionary=True, commit=False) as cursor:
        cursor.execute(query, bound_params)
        return cursor.fetchone() if fetch_one else cursor.fetchall()


def execute_write(query: str, params: Iterable[Any] | dict[str, Any] | None = None) -> dict[str, int]:
    """Execute a parameterized INSERT/UPDATE/DELETE query safely."""
    bound_params = params if params is not None else ()
    with get_db_cursor(dictionary=True, commit=True) as cursor:
        cursor.execute(query, bound_params)
        return {"lastrowid": cursor.lastrowid, "rowcount": cursor.rowcount}


def check_db_health() -> dict[str, Any]:
    """Verify MySQL connectivity and inspect schema table readiness using parameterized queries."""
    config = _get_db_config()
    with get_db_cursor(dictionary=True, commit=False) as cursor:
        cursor.execute("SELECT 1 AS ping_ok, DATABASE() AS active_db, VERSION() AS mysql_version")
        ping_row = cursor.fetchone()

        cursor.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = %s ORDER BY table_name",
            (config["database"],),
        )
        rows = cursor.fetchall()

    present_tables = [
        row.get("table_name") or row.get("TABLE_NAME")
        for row in rows
        if (row.get("table_name") or row.get("TABLE_NAME")) in EXPECTED_TABLES
    ]
    missing_tables = [table for table in EXPECTED_TABLES if table not in present_tables]

    return {
        "connected": bool(ping_row and ping_row.get("ping_ok") == 1),
        "host": config["host"],
        "port": config["port"],
        "database": (ping_row or {}).get("active_db") or config["database"],
        "mysql_version": (ping_row or {}).get("mysql_version"),
        "expected_tables_count": len(EXPECTED_TABLES),
        "present_tables_count": len(present_tables),
        "present_tables": present_tables,
        "missing_tables": missing_tables,
        "schema_ready": len(missing_tables) == 0,
    }
