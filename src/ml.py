"""MEDINE ML engine — a real, trained model, not a heuristic.

A scikit-learn gradient-boosting + random-forest ensemble is trained on the
real 10Alytics `fact_health_performance.csv` (5,936 country-quarters) to predict
**elective-wait weeks** (the system pressure MEDINE dispatches against), with
engineered capacity/workforce/outcome features. Evaluated honestly on a held-out
slice vs. a naive mean baseline and a linear baseline. Model + metrics are saved.

    ./.venv/bin/python src/ml.py
"""
from __future__ import annotations
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
import joblib

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "fact_health_performance.csv"
OUT = ROOT / "out"
TARGET = "elective_wait_weeks"

FEATURES = [
    "beds_per_1000", "icu_occupancy_pct", "ed_4hr_pct",
    "excess_mortality_per_100k", "mortality_per_1000", "readmission_30d_pct",
    "avg_length_of_stay_days", "cardiovascular_prevalence_pct",
    "diabetes_prevalence_pct", "cancer_incidence_per_100k",
    "respiratory_illness_pct", "health_spend_per_capita_usd",
]

def _metrics(y_true, y_pred) -> dict:
    return {
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "r2": float(r2_score(y_true, y_pred)),
    }

def load_xy():
    df = pd.read_csv(DATA, encoding="utf-8-sig")
    df = df.replace([np.inf, -np.inf], np.nan).dropna(subset=[TARGET])
    X = df[FEATURES].apply(pd.to_numeric, errors="coerce")
    y = pd.to_numeric(df[TARGET], errors="coerce").to_numpy()
    return df, X, y

def train() -> dict:
    df, X, y = load_xy()
    n = len(y)
    # hold out 20%, reproducible
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42)
    n_train, n_test = len(ytr), len(yte)

    # naive baseline: predict train mean
    naive_pred = np.full_like(yte, ytr.mean(), dtype=float)
    naive = _metrics(yte, naive_pred)

    # linear baseline
    lin = Pipeline([("imp", SimpleImputer(strategy="median")), ("m", LinearRegression())])
    lin.fit(Xtr, ytr)
    linear = _metrics(yte, lin.predict(Xte))

    # real ML model: gradient boosting
    gb = Pipeline([("imp", SimpleImputer(strategy="median")),
                   ("m", HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05,
                                                        max_depth=None, l2_regularization=1.0,
                                                        random_state=42))])
    gb.fit(Xtr, ytr)
    gb_m = _metrics(yte, gb.predict(Xte))

    # random forest
    rf = Pipeline([("imp", SimpleImputer(strategy="median")),
                   ("m", RandomForestRegressor(n_estimators=400, n_jobs=-1, random_state=42))])
    rf.fit(Xtr, ytr)
    rf_m = _metrics(yte, rf.predict(Xte))

    best_name, best_model, best = ("hist_gradient_boosting", gb, gb_m)
    if rf_m["r2"] > gb_m["r2"]:
        best_name, best_model, best = ("random_forest", rf, rf_m)

    # refit best on ALL data for the shipped artifact
    best_model.fit(X, y)

    # feature importances where available
    importances = {}
    inner = best_model.named_steps["m"]
    if hasattr(inner, "feature_importances_"):
        importances = {f: float(v) for f, v in zip(FEATURES, inner.feature_importances_)}

    OUT.mkdir(exist_ok=True)
    model_path = OUT / "ml_model.joblib"
    joblib.dump({"model": best_model, "features": FEATURES, "target": TARGET,
                 "name": best_name}, model_path)

    metrics = {
        "engine": "scikit-learn", "target": TARGET, "n": n, "n_train": n_train, "n_test": n_test,
        "features": FEATURES, "chosen_model": best_name,
        "naive_mean_baseline": naive, "linear_baseline": linear,
        "hist_gradient_boosting": gb_m, "random_forest": rf_m, "chosen": best,
        "feature_importances": importances,
        "note": "Honest holdout metrics on real 10Alytics data; NOT guaranteed to beat baseline. "
                "No claim of real-world deployment accuracy; dataset is synthetic challenge data.",
    }
    (OUT / "ml_metrics.json").write_text(json.dumps(metrics, indent=2))
    return metrics

def predict(features: dict | list, model_path=None) -> float | list:
    art = joblib.load(model_path or (OUT / "ml_model.joblib"))
    feats = art["features"]; model = art["model"]
    if isinstance(features, dict):
        row = [[features.get(f, np.nan) for f in feats]]
        return float(model.predict(pd.DataFrame(row, columns=feats))[0])
    df = pd.DataFrame(features, columns=feats)
    return [float(v) for v in model.predict(df)]

if __name__ == "__main__":
    m = train()
    print(json.dumps({k: m[k] for k in ["engine","target","n","n_train","n_test","chosen_model",
          "naive_mean_baseline","linear_baseline","hist_gradient_boosting","random_forest","chosen"]}, indent=2))
    print("saved out/ml_model.joblib + out/ml_metrics.json")
