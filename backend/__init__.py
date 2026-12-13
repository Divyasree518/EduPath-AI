"""Flask application factory for EduPath AI."""

import logging
import sys
import time
from flask import Flask, g, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from backend.config import get_config, load_env
from backend.routes import register_blueprints
from backend.utils.responses import APIError, error_response, success_response
from database.db import DatabaseError


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the EduPath AI Flask application."""
    load_env()

    app = Flask(__name__)
    config_obj = get_config(config_name)
    app.config.from_object(config_obj)
    _configure_logging(app)

    CORS(
        app,
        resources={r"/api/*": {"origins": app.config.get("CORS_ORIGINS", "*")}},
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        supports_credentials=False,
    )

    register_blueprints(app)
    _register_root_route(app)
    _register_security_headers(app)
    _register_error_handlers(app)

    return app


def _register_root_route(app: Flask) -> None:
    @app.get("/")
    def index():
        return success_response(
            data={
                "service": app.config.get("APP_NAME"),
                "version": app.config.get("API_VERSION"),
                "health_endpoint": "/api/health",
            },
            message="EduPath AI Backend Foundation",
        )


def _configure_logging(app: Flask) -> None:
    """Configure structured stdout logging suitable for Render and local runs without leaking secrets."""
    level_name = str(app.config.get("LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s %(name)s: %(message)s"))
        root_logger.addHandler(handler)
    root_logger.setLevel(level)
    app.logger.setLevel(level)


def _register_security_headers(app: Flask) -> None:
    req_logger = logging.getLogger("edupath.access")

    @app.before_request
    def track_request_start():
        g._req_start = time.perf_counter()

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        if not app.config.get("TESTING"):
            start = getattr(g, "_req_start", None)
            elapsed_ms = round((time.perf_counter() - start) * 1000, 1) if start is not None else 0.0
            req_logger.info("%s %s -> %s (%.1f ms)", request.method, request.path, response.status_code, elapsed_ms)
        return response


def _register_error_handlers(app: Flask) -> None:
    logger = logging.getLogger(__name__)

    @app.errorhandler(413)
    def handle_payload_too_large(err):
        return error_response(
            message="Request payload exceeds the maximum allowed limit (6 MB).",
            status_code=413,
            code="PAYLOAD_TOO_LARGE",
        )

    @app.errorhandler(APIError)
    def handle_api_error(err: APIError):
        return error_response(
            message=err.message,
            status_code=err.status_code,
            code=err.code,
            details=err.details,
        )

    @app.errorhandler(DatabaseError)
    def handle_database_error(err: DatabaseError):
        details = {"hint": err.hint} if err.hint else None
        return error_response(
            message=err.message,
            status_code=err.status_code,
            code=err.code,
            details=details,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        code = (err.name or "HTTP_ERROR").upper().replace(" ", "_")
        return error_response(
            message=err.description or "Request error",
            status_code=err.code or 500,
            code=code,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        logger.exception("Unhandled server exception: %s", err)
        message = str(err) if app.config.get("DEBUG") or app.config.get("TESTING") else "An internal server error occurred."
        return error_response(
            message=message,
            status_code=500,
            code="INTERNAL_SERVER_ERROR",
        )
