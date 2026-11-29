"""MEDINE PROOF layer: P1/P1b/P2/P3/P4/P5/P6 in ``bundle["proof"]``.

Reads generated ``out/analysis.pkl`` once via ``conftest.bundle``. No ``src/`` edits.
"""
from __future__ import annotations

import math
import re

import pytest

PROOF_IDS = ["P1", "P1b", "P2", "P3", "P4", "P5", "P6"]

NUM = re.compile(r"[-+]?\d+(?:\.\d+)?")


def _row(proof, pid: str):
    rows = proof[proof["id"] == pid]
    assert not rows.empty, f"missing proof id {pid}"
    return rows.iloc[0]


def _no_nan_anywhere(df) -> bool:
    """No NaN in proof cells; None would show as NaN in pandas."""
    try:
        return not df.isna().any().any()
    except Exception:
        # Defensive: strings are allowed, NaN/None are not.
        for col in df.columns:
            for v in df[col].tolist():
                if v is None:
                    return False
                if isinstance(v, float) and math.isnan(v):
                    return False
        return True


def test_seven_proof_ids_present(bundle):
    proof = bundle["proof"]
    assert hasattr(proof, "columns")
    ids = set(proof["id"].astype(str))
    for pid in PROOF_IDS:
        assert pid in ids, f"missing {pid}; got {sorted(ids)}"
    assert len(PROOF_IDS) == 7


def test_no_nan_in_proof(bundle):
    proof = bundle["proof"]
    assert _no_nan_anywhere(proof), proof.to_string()


def test_P1_money_does_not_buy_outcomes(bundle):
    p1 = _row(bundle["proof"], "P1")
    value = str(p1["value"])
    assert "r = -0.049" in value or "r=-0.049" in value.replace(" ", "")
    m = re.search(r"r\s*=\s*([-+]?\d+(?:\.\d+)?)", value)
    assert m, value
    r = float(m.group(1))
    assert r == pytest.approx(-0.049, abs=0.001), value
    assert "n = 5,936" in value or "n=5,936" in value or "5,936" in value
    assert "0.2%" in value
    # verified P1 n=5936; proof `column` names source columns (method has spend span)
    assert "health_spend_per_capita_usd" in str(p1["column"])


def test_P1b_present(bundle):
    p1b = _row(bundle["proof"], "P1b")
    assert "r = -0.316" in str(p1b["value"]) or "r=-0.316" in str(p1b["value"]).replace(" ", "")


def test_P2_capacity_exists_wrong_place(bundle):
    p2 = _row(bundle["proof"], "P2")
    value = str(p2["value"])
    assert "52" in value
    assert "57" in value
    assert "0 countries hold both" in value
    assert re.search(r"52\s+regions\s+Critical", value)
    assert re.search(r"57\s+Idle", value)
    # verified counts, not just substring accidents
    assert value.startswith("52 regions Critical, 57 Idle, 0 countries hold both")


def test_P3_persistent_backlog(bundle):
    p3 = _row(bundle["proof"], "P3")
    assert "23/32" in str(p3["value"])
    assert str(p3["sdg_target"]) == "12.7"


def test_P4_workforce_consumed(bundle):
    p4 = _row(bundle["proof"], "P4")
    assert str(p4["id"]) == "P4"
    method = str(p4["method"])
    m = re.search(r"r\(vacancy,\s*burnout\)\s*=\s*([-+]?\d+(?:\.\d+)?)", method)
    assert m, method
    assert float(m.group(1)) == pytest.approx(0.580, abs=0.001)
    assert "n = 1,484" in method or "n=1,484" in method or "1,484" in method


def test_P5_shock_universal_failure_national(bundle):
    p5 = _row(bundle["proof"], "P5")
    value = str(p5["value"])
    m = re.search(r"common\s+shock\s+([-+]?\d+(?:\.\d+)?)", value)
    assert m, value
    shock = float(m.group(1))
    assert shock == pytest.approx(-10.72, abs=0.01), value
    # residual SD 2.68 from method/value in generated proof; verified P5 residual=2.68
    method = str(p5["method"])
    assert "2.68" in method or "residual SD" in method
    # no NaN shock
    assert math.isfinite(shock)


def test_P6_annual_waste_bill(bundle):
    proof = bundle["proof"]
    p6 = _row(proof, "P6")
    assert str(p6["id"]) == "P6"
    # Proof value is rendered string; exact numeric bed-days come from waste_totals in bundle.
    assert "791M" in str(p6["value"]) or "790,584,137" in str(p6["value"]) or "790.6M" in str(p6["value"])
    totals = bundle["waste_totals"]
    bed_days = float(totals["bed_days"])
    assert bed_days == pytest.approx(790_584_137.0, rel=1e-6, abs=1.0), bed_days
    # verified P6 exact totals
    assert float(totals["cost_usd"]) == pytest.approx(632_467_309_600.0, rel=1e-9)
    assert float(totals["co2e_tonnes_low"]) == pytest.approx(29_963_138.8, rel=1e-6)
    assert float(totals["co2e_tonnes_high"]) == pytest.approx(70_757_280.3, rel=1e-6)
    # P6 proof method says modelled, not real-world evidence
    assert "Modelled" in str(p6["method"]) or "modelled" in str(p6["method"])
