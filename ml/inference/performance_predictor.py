"""Scikit-learn inference loader and predictor for Student Performance Prediction."""

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

ML_ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ML_ROOT / "saved_models" / "performance_model.joblib"
METRICS_PATH = ML_ROOT / "saved_models" / "performance_model_metrics.json"

FEATURE_LABELS = {
    "previous_cgpa": "Previous CGPA",
    "previous_semester_gpa": "Previous Semester GPA",
    "subject_marks_avg": "Subject-Wise Marks Avg",
    "attendance_pct": "Attendance %",
    "assignment_completion_pct": "Assignment Completion %",
    "internal_marks_pct": "Internal Exam Marks %",
    "weekly_study_hours": "Weekly Study Hours",
}

ESTIMATE_DISCLAIMER = (
    "Predicted score and category are statistical estimates derived from your submitted academic signals "
    "and historical model patterns, not guaranteed final examination results."
)

_CACHED_MODEL = None
_CACHED_METRICS = None


def load_performance_model():
    """Load serialized Scikit-learn performance regression pipeline lazily."""
    global _CACHED_MODEL
    if _CACHED_MODEL is not None:
        return _CACHED_MODEL
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"Performance model artifact not found at {MODEL_PATH}. Run 'python -m ml.training.train_performance_model' first."
        )
    _CACHED_MODEL = joblib.load(MODEL_PATH)
    return _CACHED_MODEL


def load_performance_metrics() -> dict[str, Any]:
    """Load evaluated model metrics JSON generated during training."""
    global _CACHED_METRICS
    if _CACHED_METRICS is not None:
        return _CACHED_METRICS
    if not METRICS_PATH.is_file():
        return {}
    _CACHED_METRICS = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    return _CACHED_METRICS


def get_performance_model_status() -> dict[str, Any]:
    """Return model availability, version, compared algorithms, and evaluation metrics."""
    metrics = load_performance_metrics()
    model_exists = MODEL_PATH.is_file()
    loaded = False
    load_error = None
    if model_exists:
        try:
            load_performance_model()
            loaded = True
        except Exception as exc:
            load_error = str(exc)

    return {
        "model_available": model_exists and loaded,
        "model_version": metrics.get("model_version"),
        "selected_model": metrics.get("selected_model"),
        "model_artifact": str(MODEL_PATH.relative_to(ML_ROOT.parent)),
        "dataset_rows": metrics.get("dataset_rows"),
        "feature_columns": metrics.get("feature_columns", list(FEATURE_LABELS.keys())),
        "evaluation_metrics": metrics.get("selected_metrics", {}),
        "candidate_comparison": metrics.get("candidate_comparison", {}),
        "feature_importances_pct": metrics.get("feature_importances_pct", {}),
        "trained_at": metrics.get("trained_at"),
        "load_error": load_error,
    }


def _classify_performance_and_risk(
    predicted_score: float,
    attendance_pct: float | None,
    assignment_pct: float | None,
    internal_pct: float | None,
) -> tuple[str, str]:
    """Documented deterministic classification rules for category and MySQL risk_level ENUM."""
    if predicted_score >= 85.0:
        category = "Distinction / Honors"
    elif predicted_score >= 75.0:
        category = "First Class / High Performing"
    elif predicted_score >= 60.0:
        category = "Satisfactory / Average"
    else:
        category = "Needs Academic Support"

    if (
        predicted_score < 60.0
        or (attendance_pct is not None and attendance_pct < 70.0)
        or (internal_pct is not None and internal_pct < 55.0)
    ):
        risk_level = "high"
    elif (
        predicted_score < 75.0
        or (attendance_pct is not None and attendance_pct < 80.0)
        or (assignment_pct is not None and assignment_pct < 75.0)
    ):
        risk_level = "moderate"
    else:
        risk_level = "low"

    return category, risk_level


def _build_academic_guidance(inputs: dict[str, float | None], predicted_score: float) -> tuple[list[str], list[str]]:
    areas: list[str] = []
    suggestions: list[str] = []

    att = inputs.get("attendance_pct")
    assign = inputs.get("assignment_completion_pct")
    internal = inputs.get("internal_marks_pct")
    study = inputs.get("weekly_study_hours")
    prev_cgpa = inputs.get("previous_cgpa")
    prev_sem = inputs.get("previous_semester_gpa")
    subj_avg = inputs.get("subject_marks_avg")

    if att is not None and att < 80.0:
        areas.append(f"Low class attendance ({att:.1f}%)")
        suggestions.append("Aim for at least 85% lecture attendance to capture core conceptual walkthroughs and exam cues.")
    if assign is not None and assign < 80.0:
        areas.append(f"Incomplete coursework/assignments ({assign:.1f}%)")
        suggestions.append("Complete weekly problem sets on schedule; consistent assignment work directly strengthens internal scores.")
    if internal is not None and internal < 70.0:
        areas.append(f"Internal examination marks below target ({internal:.1f}%)")
        suggestions.append("Review weak topics from internal tests with active recall and past-paper timed drills.")
    if study is not None and study < 12.0:
        areas.append(f"Limited weekly study hours ({study:.1f} hrs/wk)")
        suggestions.append("Schedule 14–18 focused study hours per week using structured blocks across core subjects.")
    if subj_avg is not None and subj_avg < 68.0:
        areas.append(f"Subject-wise average marks need reinforcement ({subj_avg:.1f}%)")
        suggestions.append("Prioritize your lowest-scoring subject first with peer study or faculty office hours.")
    if prev_cgpa is not None and prev_sem is not None and prev_sem < prev_cgpa - 0.5:
        areas.append("Recent semester GPA dipped below cumulative CGPA")
        suggestions.append("Audit workload balance from last semester to prevent mid-term burnout.")

    if not areas:
        if predicted_score >= 85.0:
            suggestions.append("Academic indicators are strong; maintain consistency and invest surplus time into projects and interview prep.")
        else:
            suggestions.append("Focus on raising internal test accuracy and consistent weekly revision to cross into Distinction tier (85+).")

    return areas, suggestions


def predict_student_performance(validated_inputs: dict[str, float | None]) -> dict[str, Any]:
    """Run trained Scikit-learn pipeline on validated features (using np.nan for omitted optional inputs)."""
    model = load_performance_model()
    metrics = load_performance_metrics()
    feature_cols = metrics.get("feature_columns", list(FEATURE_LABELS.keys()))

    row = {
        col: (validated_inputs[col] if validated_inputs.get(col) is not None else np.nan)
        for col in feature_cols
    }
    frame = pd.DataFrame([row], columns=feature_cols)

    raw_pred = float(model.predict(frame)[0])
    predicted_score = round(min(100.0, max(0.0, raw_pred)), 2)
    predicted_gpa = round(predicted_score / 10.0, 2)

    category, risk_level = _classify_performance_and_risk(
        predicted_score=predicted_score,
        attendance_pct=validated_inputs.get("attendance_pct"),
        assignment_pct=validated_inputs.get("assignment_completion_pct"),
        internal_pct=validated_inputs.get("internal_marks_pct"),
    )

    importances = metrics.get("feature_importances_pct", {})
    important_factors = [
        {
            "feature": col,
            "label": FEATURE_LABELS.get(col, col),
            "importance_pct": float(importances.get(col, 0.0)),
            "provided_value": validated_inputs.get(col),
        }
        for col in feature_cols
    ]
    important_factors.sort(key=lambda item: item["importance_pct"], reverse=True)

    improvement_areas, suggestions = _build_academic_guidance(validated_inputs, predicted_score)

    return {
        "predicted_score": predicted_score,
        "predicted_gpa": predicted_gpa,
        "performance_category": category,
        "risk_level": risk_level,
        "model_version": metrics.get("model_version", "perf-v1.0.0"),
        "model_algorithm": metrics.get("selected_model", "LinearRegression"),
        "important_factors": important_factors,
        "improvement_areas": improvement_areas,
        "suggestions": suggestions,
        "estimate_disclaimer": ESTIMATE_DISCLAIMER,
    }
