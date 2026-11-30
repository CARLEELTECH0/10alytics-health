"""Tests for the Organ & Biologics Cold-Chain Rescue engine."""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from organs import BLOOD_GROUPS, is_abo_compatible, organ_matches  # noqa: E402


def test_abo_compatibility_rules():
    for g in BLOOD_GROUPS:
        assert is_abo_compatible("O-", g) is True
        assert is_abo_compatible(g, "AB+") is True
    assert is_abo_compatible("AB+", "O-") is False
    assert is_abo_compatible("A+", "B+") is False


def test_organ_matches_safety_constraints():
    bundle = pickle.loads((ROOT / "out" / "analysis.pkl").read_bytes())
    res = organ_matches(bundle["radar"])
    rows = res["rows"]
    assert len(rows) >= 10
    for r in rows:
        assert is_abo_compatible(r["donor_abo"], r["recip_abo"])
        assert r["transit_h"] < r["cit_left_h"]
        assert r["margin_h"] > 0
        assert r["from_id"] != r["to_id"]
    cits = [r["cit_left_h"] for r in rows]
    assert cits == sorted(cits)
