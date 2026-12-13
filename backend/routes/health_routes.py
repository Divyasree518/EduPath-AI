"""Health check API blueprint."""

from flask import Blueprint, current_app
from backend.utils.responses import error_response, success_response
from database.db import DatabaseError, check_db_health

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health_check():
    """Return service health, configuration readiness, and registered API blueprints."""
    data = {
        "status": "healthy",
        "service": current_app.config.get("APP_NAME", "EduPath AI Backend"),
        "version": current_app.config.get("API_VERSION", "1.0.0"),
        "environment": "testing" if current_app.config.get("TESTING") else (
            "development" if current_app.config.get("DEBUG") else "production"
        ),
        "integrations": {
            "gemini_configured": bool(current_app.config.get("GEMINI_API_KEY")),
            "mysql_configured": bool(
                current_app.config.get("MYSQL_DATABASE") and current_app.config.get("MYSQL_USER")
            ),
        },
        "blueprints": sorted(current_app.blueprints.keys()),
    }
    return success_response(data=data, message="EduPath AI API is running")


@health_bp.get("/db/health")
def database_health_check():
    """Verify MySQL connectivity and schema readiness."""
    try:
        db_status = check_db_health()
        message = (
            "MySQL database connection is healthy"
            if db_status.get("schema_ready")
            else "MySQL connected, but some schema tables are missing"
        )
        return success_response(data=db_status, message=message)
    except DatabaseError as exc:
        details = {"hint": exc.hint or "Verify MySQL server status, database schema, and .env credentials."}
        return error_response(
            message=exc.message,
            status_code=exc.status_code,
            code=exc.code,
            details=details,
        )
