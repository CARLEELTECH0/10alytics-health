"""``src/service.py`` contract + ingest validation.

Reads actual ``REQUIRED`` / ``ENGINE`` / ``EXPIRY_KEYS``. No ``src/`` edits.
Anything not satisfiable without editing ``src/`` would be ``xfail(strict=False)``.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import service  # noqa: E402


def test_REQUIRED_tuple_contains_daily_use():
    assert hasattr(service, "REQUIRED")
    assert isinstance(service.REQUIRED, tuple), service.REQUIRED
    assert "daily_use" in service.REQUIRED
    assert service.REQUIRED == ("item", "system_id", "qty", "daily_use")
    # 5-column public contract includes expiry separately; REQUIRED itself has 4 cols
    assert service.EXPIRY_KEYS == ("expiry_date", "days_to_expiry")


def test_ENGINE():
    assert hasattr(service, "ENGINE")
    assert service.ENGINE == "medine/1.0"
    assert service.HORIZON_DAYS == 45
    assert service.SAFETY_DAYS == 7


def test_ingest_validation_missing_required_column(tmp_path):
    """read_ledger exposes ingest validation; missing daily_use fails loudly."""
    bad = tmp_path / "bad.csv"
    pd.DataFrame({
        "item": ["Insulin glargine 100IU"],
        "system_id": [101],
        "qty": [768],
        # daily_use missing
        "expiry_date": ["2026-12-05"],
    }).to_csv(bad, index=False)

    with pytest.raises(ValueError) as exc:
        service.read_ledger(bad, con=None)
    assert "daily_use" in str(exc.value)
    assert "missing required column" in str(exc.value)


def test_ingest_validation_missing_expiry(tmp_path):
    bad = tmp_path / "no_expiry.csv"
    pd.DataFrame({
        "item": ["Insulin glargine 100IU"],
        "system_id": [101],
        "qty": [768],
        "daily_use": [17.0],
    }).to_csv(bad, index=False)

    with pytest.raises(ValueError) as exc:
        service.read_ledger(bad, con=None)
    msg = str(exc.value)
    assert "expiry_date" in msg or "days_to_expiry" in msg


def test_ingest_validation_minimal_five_column_contract(tmp_path):
    good = tmp_path / "good.csv"
    pd.DataFrame({
        "item": ["Insulin glargine 100IU"],
        "system_id": [101],
        "qty": [768],
        "daily_use": [17.0],
        "expiry_date": ["2026-12-05"],
    }).to_csv(good, index=False)

    df = service.read_ledger(good, con=None)
    assert len(df) == 1
    assert list(df.columns[:0]) == []  # no assumption about extra order; columns added by engine
    for col in service.REQUIRED:
        assert col in df.columns
    assert "expiry_date" in df.columns
    assert "days_to_expiry" in df.columns
    assert "value_usd" in df.columns
    # minimal contract columns `item,system_id,qty,daily_use,expiry_date`
    assert df.loc[0, "item"] == "Insulin glargine 100IU"
    assert int(df.loc[0, "system_id"]) == 101
    assert int(df.loc[0, "qty"]) == 768
    assert float(df.loc[0, "daily_use"]) == 17.0


def test_ingest_validation_missing_required_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        service.read_ledger(tmp_path / "nope.csv", con=None)


# xfail(strict=False) policy: cannot satisfy without editing src; no src edits.
@pytest.mark.xfail(strict=False, reason="not triggered in this checkout; service exposes read_ledger validation")
def test_unknown_ingest_helper_would_xfail():
    assert hasattr(service, "nonexistent_ingest_helper_that_cannot_be_satisfied")
