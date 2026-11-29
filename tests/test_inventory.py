"""Inventory fixture + FEFO engine contract.

Raw CSV is read with header first. The raw fixture has no `status` column in this
checkout; statuses `Healthy/At risk/Critical/Expired` are computed by
`inventory.waste_risk` into `risk_band`, not read from raw CSV. No `src/` edits.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
LEDGER = ROOT / "data" / "inventory_ledger.csv"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

STATUS_NAMES = {"status", "risk_band", "risk band", "risk_status"}
EXPECTED_STATUS_COUNTS = {"Healthy": 724, "At risk": 111, "Critical": 63, "Expired": 69}


def _read_header_first(path: Path) -> list[str]:
    """Read CSV header first; find status column name from header if present."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        header = next(reader)
    return [h.strip() for h in header]


def test_inventory_csv_shape_and_integrity():
    assert LEDGER.exists(), f"missing {LEDGER}"
    header = _read_header_first(LEDGER)
    # status column name is discovered from header first, not assumed.
    status_col = next((c for c in header if c.lower() in STATUS_NAMES), None)
    # required raw columns are present; raw fixture has no separate `status`.
    assert "item" in header
    assert "system_id" in header
    assert "qty" in header
    assert "daily_use" in header
    assert "expiry_date" in header
    assert status_col is None or status_col in header

    df = pd.read_csv(LEDGER)
    assert len(df) == 967, len(df)
    assert df["item"].nunique() == 16, sorted(df["item"].unique())
    assert df["system_id"].nunique() == 212, df["system_id"].nunique()
    assert (df["qty"] >= 0).all(), "negative qty found"
    assert pd.to_numeric(df["qty"], errors="raise").notna().all()
    assert (pd.to_numeric(df["daily_use"], errors="raise") > 0).all()
    # expiry parses; no hidden inventory/expiry in supplied six files; fixture has expiry_date.
    expiry = pd.to_datetime(df["expiry_date"], errors="raise")
    assert expiry.notna().all()


def test_inventory_status_counts_724_111_63_69():
    header = _read_header_first(LEDGER)
    status_col = next((c for c in header if c.lower() in STATUS_NAMES), None)
    df = pd.read_csv(LEDGER)

    if status_col is not None and status_col in df.columns:
        # If a source status column exists, read it from that discovered name.
        raw_counts = df[status_col].value_counts().to_dict()
        assert raw_counts == EXPECTED_STATUS_COUNTS, raw_counts
        return

    # Checked-in fixture has no raw `status` column. Compute real `risk_band`
    # via `inventory.waste_risk`, not invent counts.
    import inventory

    ledger = inventory.load_ledger(LEDGER)
    risk = inventory.waste_risk(ledger)
    counts = risk["risk_band"].value_counts().to_dict()
    assert counts.get("Healthy", 0) == 724, counts
    assert counts.get("At risk", 0) == 111, counts
    assert counts.get("Critical", 0) == 63, counts
    assert counts.get("Expired", 0) == 69, counts
    assert sum(counts.values()) == 967
    assert counts == EXPECTED_STATUS_COUNTS, counts


def test_inventory_fefo_constants_and_stranded():
    import inventory

    assert inventory.HORIZON_DAYS == 45
    ledger = inventory.load_ledger(LEDGER)
    risk = inventory.waste_risk(ledger, horizon=inventory.HORIZON_DAYS)
    assert (risk["stranded_qty"] >= 0).all()
    assert (risk["stranded_usd"] >= 0).all()
    assert (risk["rescuable"] == (risk["at_risk"] & (risk["days_to_expiry"] >= 7))).all()
