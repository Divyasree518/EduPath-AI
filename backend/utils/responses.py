"""Standardized JSON response helpers and custom API exceptions."""

from datetime import datetime, timezone
from flask import jsonify


class APIError(Exception):
    """Custom exception for structured JSON API errors."""

    def __init__(self, message: str, status_code: int = 400, code: str = "BAD_REQUEST", details=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details


def success_response(data=None, message: str = "Success", status_code: int = 200):
    """Return a consistent JSON success payload."""
    payload = {
        "success": True,
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if data is not None:
        payload["data"] = data
    return jsonify(payload), status_code


def error_response(message: str, status_code: int = 400, code: str = "ERROR", details=None):
    """Return a consistent JSON error payload."""
    error_body = {
        "code": code,
        "message": message,
    }
    if details is not None:
        error_body["details"] = details

    payload = {
        "success": False,
        "error": error_body,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    return jsonify(payload), status_code


def module_status(module_name: str, summary: str):
    """Standard placeholder response for modules awaiting ML/AI integration."""
    return success_response(
        data={
            "module": module_name,
            "status": "ready_for_implementation",
            "ml_initialized": False,
            "summary": summary,
        },
        message=f"{module_name} blueprint registered",
    )
