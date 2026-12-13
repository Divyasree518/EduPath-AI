"""Generate structured career dataset, train scikit-learn career classifier, and evaluate metrics."""

from datetime import datetime, timezone
import json
from pathlib import Path
import random

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score, top_k_accuracy_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.data.career_catalog import CAREER_CATALOG

ML_ROOT = Path(__file__).resolve().parent.parent
DATASET_PATH = ML_ROOT / "data" / "career_dataset.csv"
SAVED_MODELS_DIR = ML_ROOT / "saved_models"
MODEL_PATH = SAVED_MODELS_DIR / "career_model.joblib"
METRICS_PATH = SAVED_MODELS_DIR / "career_model_metrics.json"

NUMERIC_FEATURES = [
    "skill_count",
    "education_level",
    "experience_years",
    "project_count",
    "cert_count",
]

ADJACENT_NOISE_SKILLS = [
    "Git",
    "SQL",
    "Python",
    "Linux",
    "Docker",
    "REST APIs",
    "JavaScript",
    "HTML",
    "CSS",
    "Machine Learning",
    "Data Structures",
    "Statistics",
]


SIBLING_ROLES = {
    "Python Developer": ["Full Stack Developer", "Software Engineer", "Machine Learning Engineer"],
    "Java Developer": ["Software Engineer", "Full Stack Developer", "Cloud Engineer"],
    "Full Stack Developer": ["Python Developer", "Software Engineer", "Java Developer"],
    "Data Analyst": ["Data Scientist", "Python Developer"],
    "Data Scientist": ["Data Analyst", "Machine Learning Engineer", "AI Engineer"],
    "Machine Learning Engineer": ["Data Scientist", "AI Engineer", "Python Developer"],
    "AI Engineer": ["Machine Learning Engineer", "Data Scientist", "Python Developer"],
    "Software Engineer": ["Full Stack Developer", "Java Developer", "Python Developer"],
    "Cybersecurity Analyst": ["Cloud Engineer", "Software Engineer"],
    "Cloud Engineer": ["Cybersecurity Analyst", "Software Engineer", "Python Developer"],
}


def build_structured_dataset(samples_per_role: int = 80, seed: int = 42) -> pd.DataFrame:
    """Create a realistic, reproducible career profile dataset across all 10 target roles."""
    rng = random.Random(seed)
    by_title = {r["title"]: r for r in CAREER_CATALOG}
    rows = []

    for role in CAREER_CATALOG:
        req_skills = list(role["required_skills"].keys())
        pref_skills = list(role["preferred_skills"])
        domains = list(role["domains"])
        siblings = SIBLING_ROLES.get(role["title"], [])

        for _ in range(samples_per_role):
            # Realistic skill completeness: some candidates have 35%-100% of required skills
            k_req = rng.randint(max(2, len(req_skills) // 3), len(req_skills))
            chosen_req = rng.sample(req_skills, k=k_req)

            # Sample 0 to 3 preferred skills
            k_pref = rng.randint(0, min(3, len(pref_skills)))
            chosen_pref = rng.sample(pref_skills, k=k_pref)

            # Inject 1 to 3 overlapping skills from sibling career tracks
            sibling_pool = []
            if siblings:
                sib = by_title[rng.choice(siblings)]
                sibling_pool = list(sib["required_skills"].keys()) + list(sib["preferred_skills"])
            noise_pool = [s for s in (sibling_pool + ADJACENT_NOISE_SKILLS) if s not in chosen_req and s not in chosen_pref]
            chosen_noise = rng.sample(list(dict.fromkeys(noise_pool)), k=min(rng.randint(1, 3), len(noise_pool)))

            # Only 60% of candidates explicitly state domain interests
            chosen_domains = rng.sample(domains, k=1) if rng.random() < 0.6 else []

            all_skills = list(dict.fromkeys(chosen_req + chosen_pref + chosen_noise))
            rng.shuffle(all_skills)

            if role["title"] in {"Data Scientist", "Machine Learning Engineer", "AI Engineer"}:
                edu_level = rng.choices([1, 2, 3], weights=[0.08, 0.62, 0.30])[0]
            else:
                edu_level = rng.choices([1, 2, 3], weights=[0.12, 0.72, 0.16])[0]

            exp_years = rng.choices([0, 1, 2, 3], weights=[0.40, 0.32, 0.18, 0.10])[0]
            proj_count = rng.randint(0, 5)
            cert_count = rng.choices([0, 1, 2, 3], weights=[0.50, 0.32, 0.13, 0.05])[0]

            edu_text = {1: "diploma", 2: "bachelor computer science", 3: "master computer science"}[edu_level]
            skills_text = " ".join(all_skills + chosen_domains + [edu_text])

            rows.append(
                {
                    "career_role": role["title"],
                    "required_skills_present": ", ".join(chosen_req),
                    "preferred_skills_present": ", ".join(chosen_pref),
                    "domains": ", ".join(chosen_domains),
                    "education_requirement": role["education_requirement"],
                    "experience_requirement": role["experience_requirement"],
                    "skills_text": skills_text,
                    "skill_count": len(all_skills),
                    "education_level": edu_level,
                    "experience_years": exp_years,
                    "project_count": proj_count,
                    "cert_count": cert_count,
                }
            )

    df = pd.DataFrame(rows)
    DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(DATASET_PATH, index=False)
    return df


def _build_pipeline(classifier) -> Pipeline:
    preprocessor = ColumnTransformer(
        transformers=[
            (
                "tfidf",
                TfidfVectorizer(ngram_range=(1, 2), lowercase=True, max_features=450, sublinear_tf=True),
                "skills_text",
            ),
            ("num", StandardScaler(), NUMERIC_FEATURES),
        ]
    )
    return Pipeline([("features", preprocessor), ("clf", classifier)])


def train_and_evaluate() -> dict:
    """Train candidate scikit-learn classifiers, evaluate honestly, and persist the winning model."""
    df = build_structured_dataset(samples_per_role=80, seed=42)

    X = df[["skills_text", *NUMERIC_FEATURES]]
    y = df["career_role"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=42
    )

    candidates = {
        "LogisticRegression": LogisticRegression(max_iter=1000, C=1.5, random_state=42),
        "RandomForestClassifier": RandomForestClassifier(n_estimators=220, max_depth=18, random_state=42),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    comparison = {}
    best_name = None
    best_score = -1.0
    best_pipeline = None
    best_report = None

    for name, clf in candidates.items():
        pipe = _build_pipeline(clf)
        cv_scores = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="accuracy")
        pipe.fit(X_train, y_train)

        y_pred = pipe.predict(X_test)
        y_proba = pipe.predict_proba(X_test)
        classes = pipe.named_steps["clf"].classes_

        acc = float(accuracy_score(y_test, y_pred))
        macro_f1 = float(f1_score(y_test, y_pred, average="macro"))
        weighted_f1 = float(f1_score(y_test, y_pred, average="weighted"))
        top3_acc = float(top_k_accuracy_score(y_test, y_proba, k=3, labels=classes))
        top5_acc = float(top_k_accuracy_score(y_test, y_proba, k=5, labels=classes))

        comparison[name] = {
            "test_accuracy": round(acc, 4),
            "macro_f1": round(macro_f1, 4),
            "weighted_f1": round(weighted_f1, 4),
            "top_3_accuracy": round(top3_acc, 4),
            "top_5_accuracy": round(top5_acc, 4),
            "cv_5fold_mean_accuracy": round(float(np.mean(cv_scores)), 4),
            "cv_5fold_std": round(float(np.std(cv_scores)), 4),
        }

        if macro_f1 > best_score:
            best_score = macro_f1
            best_name = name
            best_pipeline = pipe
            best_report = classification_report(y_test, y_pred, output_dict=True)

    SAVED_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_pipeline, MODEL_PATH)

    metrics_payload = {
        "model_name": best_name,
        "dataset_path": str(DATASET_PATH.relative_to(ML_ROOT.parent)),
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "num_classes": int(y.nunique()),
        "classes": sorted(y.unique().tolist()),
        "numeric_features": NUMERIC_FEATURES,
        "selected_metrics": comparison[best_name],
        "candidate_comparison": comparison,
        "per_class_metrics": {
            cls: {
                "precision": round(float(best_report[cls]["precision"]), 4),
                "recall": round(float(best_report[cls]["recall"]), 4),
                "f1_score": round(float(best_report[cls]["f1-score"]), 4),
                "support": int(best_report[cls]["support"]),
            }
            for cls in sorted(y.unique().tolist())
        },
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    METRICS_PATH.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
    return metrics_payload


if __name__ == "__main__":
    results = train_and_evaluate()
    print(json.dumps(results["candidate_comparison"], indent=2))
    print("Selected Model:", results["model_name"], "Metrics:", results["selected_metrics"])
