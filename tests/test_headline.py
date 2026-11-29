"""``out/headline.json`` headline contract.

Reads generated headline JSON. Skips with clear message if artifact absent.
No ``src/`` edits.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HEADLINE = ROOT / "out" / "headline.json"

REQUIRED_KEYS = {
    "countries",
    "regions",
    "common_ed_shock",
    "ed_decline_range",
    "ed_residual_sd",
    "avoidable_bed_days",
    "avoidable_cost_usd",
    "co2e_tonnes",
    "co2e_tonnes_low",
    "co2e_tonnes_high",
    "critical_regions",
    "idle_regions",
    "dispatch_matches",
    "procurement_to_close_usd",
    "behind_ed",
    "behind_wait",
    "persistent_backlog",
}


@pytest.fixture(scope="module")
def headline() -> dict:
    if not HEADLINE.exists():
        pytest.skip(
            f"headline artifact missing: {HEADLINE} not found. "
            "Generate `out/headline.json` with `./.venv/bin/python src/report.py` "
            "or use checked-in generated output; `out/` is gitignored. "
            "No `src/` edit is made."
        )
    return json.loads(HEADLINE.read_text())


def test_headline_keys(headline):
    missing = REQUIRED_KEYS - set(headline)
    assert not missing, f"missing keys: {sorted(missing)}; got {sorted(headline)}"
    # generated headline has exactly these keys in this checkout; allow extras for future
    assert REQUIRED_KEYS.issubset(headline.keys())


def test_headline_counts(headline):
    assert headline["countries"] == 32
    assert headline["regions"] == 212
    assert headline["critical_regions"] == 52
    assert headline["idle_regions"] == 57
    assert headline["dispatch_matches"] == 5
    assert headline["persistent_backlog"] == 23


def test_headline_procurement_ratio(headline):
    procurement = float(headline["procurement_to_close_usd"])
    avoidable = float(headline["avoidable_cost_usd"])
    assert procurement > 0
    assert avoidable > 0
    ratio = procurement / avoidable
    # verified: USD681.3m / USD632.5bn = 0.108% = 0.00108 < 0.002
    assert ratio < 0.002, ratio
    assert ratio == pytest.approx(0.00108, abs=0.0001), ratio


def test_headline_no_nan(headline):
    def walk(v):
        if isinstance(v, float):
            assert v == v and v not in (float("inf"), float("-inf"))
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(headline)


def test_headline_verified_numbers(headline):
    assert headline["common_ed_shock"] == pytest.approx(-10.72, abs=0.01)
    assert headline["ed_residual_sd"] == pytest.approx(2.68, abs=0.01)
    assert headline["avoidable_bed_days"] == pytest.approx(790_584_137.0, rel=1e-6)
    assert headline["avoidable_cost_usd"] == pytest.approx(632_467_309_600.0, rel=1e-9)
    assert headline["procurement_to_close_usd"] == pytest.approx(681_297_509.5856447, rel=1e-6)
    assert headline["co2e_tonnes_low"] == pytest.approx(29_963_138.8, rel=1e-6)
    assert headline["co2e_tonnes_high"] == pytest.approx(70_757_280.3, rel=1e-6)
