"""Generate academic performance dataset, compare 3 scikit-learn regressors, and save best pipeline."""

from datetime import datetime, timezone
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import KFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ML_ROOT = Path(__file__).resolve().parent.parent
DATASET_PATH = ML_ROOT / "data" / "student_performance_dataset.csv"
SAVED_MODELS_DIR = ML_ROOT / "saved_models"
MODEL_PATH = SAVED_MODELS_DIR / "performance_model.joblib"
METRICS_PATH = SAVED_MODELS_DIR / "performance_model_metrics.json"

MODEL_VERSION = "perf-v1.0.0"

FEATURE_COLUMNS = [
    "previous_cgpa",
    "previous_semester_gpa",
    "subject_marks_avg",
    "attendance_pct",
    "assignment_completion_pct",
    "internal_marks_pct",
    "weekly_study_hours",
]


def build_academic_dataset(n_samples: int = 1000, seed: int = 42) -> pd.DataFrame:
    """Create a realistic student academic performance dataset with natural variance and missingness."""
    rng = np.random.default_rng(seed)

    previous_cgpa = np.clip(rng.normal(7.7, 1.15, n_samples), 4.0, 9.9)
    gpa_drift = rng.normal(0.05, 0.45, n_samples)
    previous_semester_gpa = np.clip(previous_cgpa + gpa_drift, 3.8, 10.0)

    attendance_pct = np.clip(rng.normal(82.0, 12.0, n_samples), 40.0, 100.0)
    weekly_study_hours = np.clip(rng.normal(17.5, 7.5, n_samples), 2.0, 45.0)
    assignment_completion_pct = np.clip(
        50.0 + 0.35 * attendance_pct + 0.65 * np.minimum(weekly_study_hours, 30.0) + rng.normal(0, 8.0, n_samples),
        30.0,
        100.0,
    )
    internal_marks_pct = np.clip(
        0.42 * (previous_cgpa * 10.0)
        + 0.25 * attendance_pct
        + 0.25 * assignment_completion_pct
        + 0.30 * np.minimum(weekly_study_hours, 32.0)
        + rng.normal(0, 5.5, n_samples),
        30.0,
        100.0,
    )
    subject_marks_avg = np.clip(
        0.55 * (previous_semester_gpa * 10.0) + 0.42 * internal_marks_pct + rng.normal(0, 4.8, n_samples),
        32.0,
        100.0,
    )

    # Realistic non-linear academic score outcome (0-100) with diminishing returns on study hours & attendance threshold penalty
    study_effect = 12.0 * (1.0 - np.exp(-weekly_study_hours / 14.0))
    attendance_penalty = np.where(attendance_pct < 75.0, -0.22 * (75.0 - attendance_pct), 0.0)
    interaction = 0.04 * ((attendance_pct - 75.0) * (assignment_completion_pct - 75.0) / 100.0)

    raw_score = (
        0.24 * (previous_cgpa * 10.0)
        + 0.16 * (previous_semester_gpa * 10.0)
        + 0.22 * subject_marks_avg
        + 0.24 * internal_marks_pct
        + 0.10 * assignment_completion_pct
        + 0.04 * attendance_pct
        + study_effect
        - 7.5
        + attendance_penalty
        + interaction
        + rng.normal(0, 2.6, n_samples)
    )
    final_score = np.round(np.clip(raw_score, 25.0, 99.0), 2)

    df = pd.DataFrame(
        {
            "previous_cgpa": np.round(previous_cgpa, 2),
            "previous_semester_gpa": np.round(previous_semester_gpa, 2),
            "subject_marks_avg": np.round(subject_marks_avg, 2),
            "attendance_pct": np.round(attendance_pct, 1),
            "assignment_completion_pct": np.round(assignment_completion_pct, 1),
            "internal_marks_pct": np.round(internal_marks_pct, 1),
            "weekly_study_hours": np.round(weekly_study_hours, 1),
            "final_score": final_score,
        }
    )

    # Inject realistic ~5% missingness into optional historical columns to train median imputation cleanly
    miss_prev_gpa = rng.random(n_samples) < 0.06
    miss_subj = rng.random(n_samples) < 0.05
    df.loc[miss_prev_gpa, "previous_semester_gpa"] = np.nan
    df.loc[miss_subj, "subject_marks_avg"] = np.nan

    DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(DATASET_PATH, index=False)
    return df


def _extract_feature_importances(pipeline: Pipeline) -> dict[str, float]:
    clf = pipeline.named_steps["regressor"]
    if hasattr(clf, "feature_importances_"):
        raw = np.asarray(clf.feature_importances_, dtype=float)
    elif hasattr(clf, "coef_"):
        raw = np.abs(np.asarray(clf.coef_, dtype=float))
    else:
        raw = np.ones(len(FEATURE_COLUMNS), dtype=float)

    total = float(np.sum(raw)) or 1.0
    normalized = {
        col: round(float(val / total) * 100.0, 2)
        for col, val in zip(FEATURE_COLUMNS, raw)
    }
    return dict(sorted(normalized.items(), key=lambda kv: kv[1], reverse=True))


def train_and_evaluate_performance() -> dict:
    """Train and compare LinearRegression, RandomForestRegressor, and GradientBoostingRegressor."""
    df = build_academic_dataset(n_samples=1000, seed=42)

    X = df[FEATURE_COLUMNS]
    y = df["final_score"]

    # Strict train/test separation before any imputation or scaling to avoid data leakage
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.20, random_state=42)

    candidates = {
        "LinearRegression": LinearRegression(),
        "RandomForestRegressor": RandomForestRegressor(n_estimators=220, max_depth=12, min_samples_leaf=3, random_state=42),
        "GradientBoostingRegressor": GradientBoostingRegressor(
            n_estimators=220, learning_rate=0.05, max_depth=4, subsample=0.85, random_state=42
        ),
    }

    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    comparison = {}
    best_name = None
    best_rmse = float("inf")
    best_pipeline = None

    for name, reg in candidates.items():
        pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("regressor", reg),
            ]
        )

        cv_r2 = cross_val_score(pipe, X_train, y_train, cv=kf, scoring="r2")
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)

        mae = float(mean_absolute_error(y_test, preds))
        rmse = float(root_mean_squared_error(y_test, preds))
        r2 = float(r2_score(y_test, preds))

        comparison[name] = {
            "mae": round(mae, 4),
            "rmse": round(rmse, 4),
            "r2_score": round(r2, 4),
            "cv_5fold_r2_mean": round(float(np.mean(cv_r2)), 4),
            "cv_5fold_r2_std": round(float(np.std(cv_r2)), 4),
        }

        if rmse < best_rmse:
            best_rmse = rmse
            best_name = name
            best_pipeline = pipe

    SAVED_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_pipeline, MODEL_PATH)

    feature_importances = _extract_feature_importances(best_pipeline)

    metrics_payload = {
        "model_version": MODEL_VERSION,
        "selected_model": best_name,
        "dataset_path": str(DATASET_PATH.relative_to(ML_ROOT.parent)),
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "feature_columns": FEATURE_COLUMNS,
        "selected_metrics": comparison[best_name],
        "candidate_comparison": comparison,
        "feature_importances_pct": feature_importances,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    METRICS_PATH.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
    return metrics_payload


if __name__ == "__main__":
    summary = train_and_evaluate_performance()
    print(json.dumps(summary["candidate_comparison"], indent=2))
    print("Selected Model:", summary["selected_model"], "Metrics:", summary["selected_metrics"])
