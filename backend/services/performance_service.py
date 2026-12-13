"""Business logic for ML-based Student Performance Prediction & MySQL persistence."""

import json
from typing import Any

from backend.utils.auth_helpers import _parse_json_field
from backend.utils.responses import APIError
from database.db import execute_query, execute_write
from ml.inference.performance_predictor import get_performance_model_status, predict_student_performance


def _iso(val: Any) -> str | None:
    return val.isoformat() if hasattr(val, "isoformat") else (str(val) if val is not None else None)


def _parse_bounded_float(
    data: dict[str, Any],
    key: str,
    min_val: float,
    max_val: float,
    required: bool = False,
) -> float | None:
    val = data.get(key)
    if val is None or val == "":
        if required:
            raise APIError(f"'{key}' is required.", status_code=400, code="VALIDATION_ERROR")
        return None
    if isinstance(val, bool):
        raise APIError(f"'{key}' must be a valid number.", status_code=400, code="VALIDATION_ERROR")
    try:
        num = float(val)
    except (TypeError, ValueError) as exc:
        raise APIError(f"'{key}' must be a valid number.", status_code=400, code="VALIDATION_ERROR") from exc
    if num < min_val or num > max_val:
        raise APIError(
            f"'{key}' must be between {min_val} and {max_val}.",
            status_code=400,
            code="VALIDATION_ERROR",
        )
    return round(num, 2)


def _parse_subject_marks(data: dict[str, Any]) -> tuple[list[float], float | None]:
    """Parse optional subject_marks array or fallback to subject_marks_avg (0-100)."""
    raw_marks = data.get("subject_marks")
    parsed_marks: list[float] = []

    if raw_marks not in (None, "", []):
        if isinstance(raw_marks, str):
            parts = [p.strip() for p in raw_marks.split(",") if p.strip()]
        elif isinstance(raw_marks, list):
            parts = raw_marks
        else:
            raise APIError("'subject_marks' must be a list of numbers or comma-separated scores.", status_code=400, code="VALIDATION_ERROR")

        for item in parts:
            if isinstance(item, bool):
                raise APIError("Subject marks must be numeric values between 0 and 100.", status_code=400, code="VALIDATION_ERROR")
            try:
                score = float(item)
            except (TypeError, ValueError) as exc:
                raise APIError("Subject marks must be numeric values between 0 and 100.", status_code=400, code="VALIDATION_ERROR") from exc
            if score < 0 or score > 100:
                raise APIError("Each subject mark must be between 0 and 100.", status_code=400, code="VALIDATION_ERROR")
            parsed_marks.append(round(score, 2))

    if parsed_marks:
        avg_marks = round(sum(parsed_marks) / len(parsed_marks), 2)
        return parsed_marks, avg_marks

    avg_only = _parse_bounded_float(data, "subject_marks_avg", 0.0, 100.0, required=False)
    return [], avg_only


def validate_performance_inputs(data: dict[str, Any]) -> tuple[dict[str, float | None], list[float]]:
    """Validate academic features cleanly without inventing missing student metrics."""
    if not isinstance(data, dict):
        raise APIError("Request body must be a valid JSON object.", status_code=400, code="INVALID_PAYLOAD")

    subject_marks_list, subject_marks_avg = _parse_subject_marks(data)

    validated = {
        "previous_cgpa": _parse_bounded_float(data, "previous_cgpa", 0.0, 10.0, required=False),
        "previous_semester_gpa": _parse_bounded_float(data, "previous_semester_gpa", 0.0, 10.0, required=False),
        "subject_marks_avg": subject_marks_avg,
        "attendance_pct": _parse_bounded_float(data, "attendance_pct", 0.0, 100.0, required=True),
        "assignment_completion_pct": _parse_bounded_float(data, "assignment_completion_pct", 0.0, 100.0, required=True),
        "internal_marks_pct": _parse_bounded_float(data, "internal_marks_pct", 0.0, 100.0, required=True),
        "weekly_study_hours": _parse_bounded_float(data, "weekly_study_hours", 0.0, 80.0, required=True),
    }

    return validated, subject_marks_list


def predict_and_save_performance(user: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """Validate inputs, run ML regression pipeline, and save prediction record in MySQL."""
    validated, subject_marks = validate_performance_inputs(payload)

    # If student omitted previous_cgpa in payload, use their saved non-zero CGPA from MySQL profile (never invent if 0)
    if validated["previous_cgpa"] is None and user.get("cgpa") and float(user["cgpa"]) > 0:
        validated["previous_cgpa"] = round(float(user["cgpa"]), 2)

    prediction = predict_student_performance(validated)
    user_id = int(user["id"])

    details_json = {
        "input_features": validated,
        "subject_marks": subject_marks,
        "predicted_score": prediction["predicted_score"],
        "performance_category": prediction["performance_category"],
        "model_version": prediction["model_version"],
        "model_algorithm": prediction["model_algorithm"],
        "important_factors": prediction["important_factors"],
        "improvement_areas": prediction["improvement_areas"],
        "suggestions": prediction["suggestions"],
        "estimate_disclaimer": prediction["estimate_disclaimer"],
    }

    write_res = execute_write(
        """
        INSERT INTO predictions (
            user_id,
            prediction_type,
            current_cgpa,
            attendance_pct,
            weekly_study_hours,
            assignment_completion_pct,
            predicted_gpa,
            placement_probability,
            risk_level,
            details
        )
        VALUES (%s, 'performance', %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            validated["previous_cgpa"],
            validated["attendance_pct"],
            validated["weekly_study_hours"],
            validated["assignment_completion_pct"],
            prediction["predicted_gpa"],
            None,
            prediction["risk_level"],
            json.dumps(details_json),
        ),
    )

    prediction_id = int(write_res["lastrowid"])
    return get_performance_detail(user_id, prediction_id)


def get_performance_history(user_id: int) -> list[dict[str, Any]]:
    """Fetch all performance predictions strictly owned by the authenticated student."""
    rows = execute_query(
        """
        SELECT
            id,
            current_cgpa,
            attendance_pct,
            weekly_study_hours,
            assignment_completion_pct,
            predicted_gpa,
            risk_level,
            details,
            created_at
        FROM predictions
        WHERE user_id = %s AND prediction_type = 'performance'
        ORDER BY created_at DESC, id DESC
        """,
        (user_id,),
    )
    return [_format_prediction_row(r) for r in rows]


def get_performance_detail(user_id: int, prediction_id: int) -> dict[str, Any]:
    """Fetch a single performance prediction strictly owned by the authenticated student."""
    row = execute_query(
        """
        SELECT
            id,
            current_cgpa,
            attendance_pct,
            weekly_study_hours,
            assignment_completion_pct,
            predicted_gpa,
            risk_level,
            details,
            created_at
        FROM predictions
        WHERE id = %s AND user_id = %s AND prediction_type = 'performance'
        LIMIT 1
        """,
        (prediction_id, user_id),
        fetch_one=True,
    )
    if not row:
        raise APIError("Performance prediction record not found.", status_code=404, code="PREDICTION_NOT_FOUND")
    return _format_prediction_row(row)


def _format_prediction_row(row: dict[str, Any]) -> dict[str, Any]:
    details = _parse_json_field(row.get("details"), {})
    if not isinstance(details, dict):
        details = {}

    predicted_gpa = float(row["predicted_gpa"]) if row.get("predicted_gpa") is not None else None
    predicted_score = details.get("predicted_score")
    if predicted_score is None and predicted_gpa is not None:
        predicted_score = round(predicted_gpa * 10.0, 2)

    return {
        "id": int(row["id"]),
        "current_cgpa": float(row["current_cgpa"]) if row.get("current_cgpa") is not None else None,
        "attendance_pct": float(row["attendance_pct"]) if row.get("attendance_pct") is not None else None,
        "weekly_study_hours": float(row["weekly_study_hours"]) if row.get("weekly_study_hours") is not None else None,
        "assignment_completion_pct": (
            float(row["assignment_completion_pct"]) if row.get("assignment_completion_pct") is not None else None
        ),
        "predicted_score": float(predicted_score) if predicted_score is not None else None,
        "predicted_gpa": predicted_gpa,
        "performance_category": details.get("performance_category"),
        "risk_level": row.get("risk_level"),
        "model_version": details.get("model_version"),
        "model_algorithm": details.get("model_algorithm"),
        "input_features": details.get("input_features", {}),
        "subject_marks": details.get("subject_marks", []),
        "important_factors": details.get("important_factors", []),
        "improvement_areas": details.get("improvement_areas", []),
        "suggestions": details.get("suggestions", []),
        "estimate_disclaimer": details.get("estimate_disclaimer", ""),
        "created_at": _iso(row.get("created_at")),
    }


def get_model_status() -> dict[str, Any]:
    """Return Student Performance ML model status and evaluation metrics."""
    return get_performance_model_status()
