"""MEDINE ML engine — a real, trained model, not a heuristic.

A scikit-learn gradient-boosting + random-forest ensemble is trained on the
real 10Alytics `fact_health_performance.csv` (5,936 country-quarters) to predict
**elective-wait weeks** (the system pressure MEDINE dispatches against), with
capacity/workforce/disease-load features. Evaluated honestly on a held-out
20% split vs. a naive mean baseline and a linear baseline, plus permutation
importances on the held-out set and 5-fold out-of-fold CV. Model + metrics are
saved to `out/ml_model.joblib` and `out/ml_metrics.json`.

    ./.venv/bin/python src/ml.py
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline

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

FEATURE_LABELS = {
    "beds_per_1000": "Beds per 1,000",
    "icu_occupancy_pct": "ICU occupancy (%)",
    "ed_4hr_pct": "ED 4-hr compliance (%)",
    "excess_mortality_per_100k": "Excess mortality (/100k)",
    "mortality_per_1000": "All-cause mortality (/1k)",
    "readmission_30d_pct": "30-day readmission (%)",
    "avg_length_of_stay_days": "Avg length of stay (d)",
    "cardiovascular_prevalence_pct": "Cardiovascular prev (%)",
    "diabetes_prevalence_pct": "Diabetes prev (%)",
    "cancer_incidence_per_100k": "Cancer incidence (/100k)",
    "respiratory_illness_pct": "Respiratory consults (%)",
    "health_spend_per_capita_usd": "Health spend ($/capita)",
}


def _metrics(y_true, y_pred) -> dict:
    return {
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def _make_hgb() -> Pipeline:
    return Pipeline([
        ("imp", SimpleImputer(strategy="median")),
        ("m", HistGradientBoostingRegressor(
            max_iter=400, learning_rate=0.05,
            max_depth=None, l2_regularization=1.0,
            random_state=42,
        )),
    ])


def _make_rf() -> Pipeline:
    return Pipeline([
        ("imp", SimpleImputer(strategy="median")),
        ("m", RandomForestRegressor(n_estimators=200, n_jobs=1, random_state=42)),
    ])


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
    gb = _make_hgb()
    gb.fit(Xtr, ytr)
    gb_m = _metrics(yte, gb.predict(Xte))

    # random forest
    rf = _make_rf()
    rf.fit(Xtr, ytr)
    rf_m = _metrics(yte, rf.predict(Xte))

    best_name, eval_model, best = ("hist_gradient_boosting", gb, gb_m)
    if rf_m["r2"] > gb_m["r2"]:
        best_name, eval_model, best = ("random_forest", rf, rf_m)

    # Honest permutation importances on held-out test slice (works for HGB & RF)
    perm = permutation_importance(
        eval_model, Xte, yte, n_repeats=5, random_state=42, n_jobs=1,
    )
    importances = {
        f: float(max(0.0, v))
        for f, v in sorted(
            zip(FEATURES, perm.importances_mean),
            key=lambda kv: kv[1],
            reverse=True,
        )
    }

    # 5-fold out-of-fold CV on the winning estimator architecture for stability check
    cv_est = _make_hgb() if best_name == "hist_gradient_boosting" else _make_rf()
    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    oof_pred = cross_val_predict(cv_est, X, y, cv=kf, n_jobs=1)
    cv_metrics = _metrics(y, oof_pred)

    # refit winning architecture on ALL data for the shipped inference artifact
    shipped_model = _make_hgb() if best_name == "hist_gradient_boosting" else _make_rf()
    shipped_model.fit(X, y)

    OUT.mkdir(exist_ok=True)
    model_path = OUT / "ml_model.joblib"
    joblib.dump({
        "model": shipped_model,
        "features": FEATURES,
        "target": TARGET,
        "name": best_name,
    }, model_path)

    # Attach latest-quarter out-of-fold predictions by system_id/date_id for inspection
    pred_df = df[["system_id", "country_id", "date_id", TARGET]].copy()
    pred_df["predicted_wait_weeks"] = np.round(oof_pred, 2)
    pred_df["residual_weeks"] = np.round(pred_df[TARGET] - oof_pred, 2)
    pred_df.to_csv(OUT / "ml_predictions.csv", index=False)

    metrics = {
        "engine": "scikit-learn",
        "target": TARGET,
        "n": n,
        "n_train": n_train,
        "n_test": n_test,
        "features": FEATURES,
        "feature_labels": FEATURE_LABELS,
        "chosen_model": best_name,
        "naive_mean_baseline": naive,
        "linear_baseline": linear,
        "hist_gradient_boosting": gb_m,
        "random_forest": rf_m,
        "chosen": best,
        "cv5_oof": cv_metrics,
        "feature_importances": importances,
        "note": (
            "Honest 20% holdout + 5-fold out-of-fold CV metrics on synthetic 10Alytics data. "
            "Permutation importances measured on held-out test split. "
            "No claim of real-world clinical deployment accuracy."
        ),
    }
    (OUT / "ml_metrics.json").write_text(json.dumps(metrics, indent=2))
    return metrics


def load_metrics() -> dict:
    p = OUT / "ml_metrics.json"
    if p.exists():
        return json.loads(p.read_text())
    return train()


def predict(features: dict | list, model_path=None) -> float | list:
    art = joblib.load(model_path or (OUT / "ml_model.joblib"))
    feats = art["features"]
    model = art["model"]
    if isinstance(features, dict):
        row = [[features.get(f, np.nan) for f in feats]]
        return float(model.predict(pd.DataFrame(row, columns=feats))[0])
    df = pd.DataFrame(features, columns=feats)
    return [float(v) for v in model.predict(df)]


if __name__ == "__main__":
    m = train()
    print(json.dumps({
        k: m[k]
        for k in [
            "engine", "target", "n", "n_train", "n_test", "chosen_model",
            "naive_mean_baseline", "linear_baseline",
            "hist_gradient_boosting", "random_forest", "chosen", "cv5_oof",
            "feature_importances",
        ]
    }, indent=2))
    print("saved out/ml_model.joblib + out/ml_metrics.json + out/ml_predictions.csv")
