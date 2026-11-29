"""MEDINE scikit-learn ML engine tests (``src/ml.py`` + ``out/ml_metrics.json``)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUT = ROOT / "out"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import ml  # noqa: E402


def test_ml_artifacts_and_metrics_present():
    metrics_path = OUT / "ml_metrics.json"
    model_path = OUT / "ml_model.joblib"
    assert metrics_path.exists(), "out/ml_metrics.json missing; run src/ml.py or src/pipeline.py"
    assert model_path.exists(), "out/ml_model.joblib missing; run src/ml.py or src/pipeline.py"
    m = json.loads(metrics_path.read_text())
    assert m["engine"] == "scikit-learn"
    assert m["target"] == "elective_wait_weeks"
    assert m["n"] == 5936
    assert m["chosen"]["r2"] > m["linear_baseline"]["r2"]
    assert m["chosen"]["r2"] > m["naive_mean_baseline"]["r2"]
    assert m["chosen"]["rmse"] < m["linear_baseline"]["rmse"]
    assert m["chosen"]["r2"] >= 0.75
    assert isinstance(m["feature_importances"], dict) and len(m["feature_importances"]) == len(ml.FEATURES)
    assert all(math.isfinite(float(v)) for v in m["feature_importances"].values())


def test_ml_predict_roundtrip():
    _, X, _ = ml.load_xy()
    sample = X.iloc[0].to_dict()
    pred_one = ml.predict(sample)
    assert isinstance(pred_one, float) and math.isfinite(pred_one) and pred_one >= 0.0
    preds = ml.predict(X.iloc[:5].to_dict(orient="records"))
    assert len(preds) == 5
    assert all(isinstance(v, float) and math.isfinite(v) for v in preds)
