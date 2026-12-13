"""Database package for EduPath AI."""

from database.db import (
    DatabaseError,
    EXPECTED_TABLES,
    check_db_health,
    execute_query,
    execute_write,
    get_db_connection,
    get_db_cursor,
)

__all__ = [
    "DatabaseError",
    "EXPECTED_TABLES",
    "check_db_health",
    "execute_query",
    "execute_write",
    "get_db_connection",
    "get_db_cursor",
]
