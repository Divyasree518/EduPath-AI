"""Scikit-learn inference loader and probability predictor for career recommendations."""

import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

ML_ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ML_ROOT / "saved_models" / "career_model.joblib"
METRICS_PATH = ML_ROOT / "saved_models" / "career_model_metrics.json"

_CACHED_MODEL = None
_CACHED_METRICS = None


def load_career_model():
    """Load the serialized Scikit-learn career recommendation pipeline lazily."""
    global _CACHED_MODEL
    if _CACHED_MODEL is not None:
        return _CACHED_MODEL
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"Career model artifact not found at {MODEL_PATH}. Run 'python -m ml.training.train_career_model' first."
        )
    _CACHED_MODEL = joblib.load(MODEL_PATH)
    return _CACHED_MODEL


def load_career_metrics() -> dict[str, Any]:
    """Load evaluated model metrics JSON generated during training."""
    global _CACHED_METRICS
    if _CACHED_METRICS is not None:
        return _CACHED_METRICS
    if not METRICS_PATH.is_file():
        return {}
    _CACHED_METRICS = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    return _CACHED_METRICS


def get_career_model_status() -> dict[str, Any]:
    """Return actual model availability, training metadata, and evaluation metrics."""
    metrics = load_career_metrics()
    model_exists = MODEL_PATH.is_file()
    loaded = False
    load_error = None
    if model_exists:
        try:
            load_career_model()
            loaded = True
        except Exception as exc:
            load_error = str(exc)

    return {
        "model_available": model_exists and loaded,
        "model_artifact": str(MODEL_PATH.relative_to(ML_ROOT.parent)),
        "algorithm": metrics.get("model_name"),
        "dataset_rows": metrics.get("dataset_rows"),
        "num_classes": metrics.get("num_classes"),
        "classes": metrics.get("classes", []),
        "evaluation_metrics": metrics.get("selected_metrics", {}),
        "candidate_comparison": metrics.get("candidate_comparison", {}),
        "trained_at": metrics.get("trained_at"),
        "load_error": load_error,
    }


def predict_career_probabilities(profile_features: dict[str, Any]) -> dict[str, float]:
    """Run Scikit-learn predict_proba and return role -> confidence % mapping (0-100)."""
    model = load_career_model()

    frame = pd.DataFrame(
        [
            {
                "skills_text": profile_features.get("skills_text", ""),
                "skill_count": int(profile_features.get("skill_count", 0)),
                "education_level": int(profile_features.get("education_level", 0)),
                "experience_years": int(profile_features.get("experience_years", 0)),
                "project_count": int(profile_features.get("project_count", 0)),
                "cert_count": int(profile_features.get("cert_count", 0)),
            }
        ]
    )

    proba_row = model.predict_proba(frame)[0]
    classes = model.named_steps["clf"].classes_
    return {
        str(role_title): round(float(prob) * 100.0, 2)
        for role_title, prob in zip(classes, proba_row)
    }
