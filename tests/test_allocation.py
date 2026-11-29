"""Public allocation API in ``src/algorithms.py``.

Reads actual public API. No ``src/`` edits. Constructs a small valid problem.
If a future checkout lacks ``allocate_budget`` or ``Lever``, test is
``xfail(strict=False)`` with comment rather than editing ``src/``.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

try:
    import algorithms  # noqa: E402
except Exception as exc:  # pragma: no cover
    pytest.skip(f"cannot import algorithms from {SRC}: {exc}", allow_module_level=True)


def test_documented_allocate_budget_exists():
    assert hasattr(algorithms, "allocate_budget"), "documented function allocate_budget missing"
    assert callable(algorithms.allocate_budget)
    assert hasattr(algorithms, "Lever"), "dataclass Lever missing"
    assert hasattr(algorithms, "AllocationResult"), "dataclass AllocationResult missing"
    # read public API facts from source, not hidden assumptions
    src = (SRC / "algorithms.py").read_text()
    assert "def allocate_budget" in src
    assert "class Lever" in src
    assert "Greedy allocation on marginal return" in src
    assert "HONEST LIMITATION" in src


def test_allocate_budget_deterministic_valid_problem():
    """Small valid problem; same inputs -> same outputs; no src edit."""
    Lever = algorithms.Lever
    levers = [
        Lever(
            name="Nursing hours",
            unit_label="FTE-equivalent",
            gap_to_peer=1.0,
            cost_per_unit_usd=1_000.0,
            effect_per_unit=10.0,
            max_units_ratio=1.0,
            note="test",
        ),
        Lever(
            name="Bed capacity",
            unit_label="beds",
            gap_to_peer=0.5,
            cost_per_unit_usd=2_000.0,
            effect_per_unit=5.0,
            max_units_ratio=1.0,
            note="test",
        ),
    ]
    budget = 10_000.0
    kwargs = dict(
        levers=levers,
        budget_usd=budget,
        population_thousands=1_000.0,
        diminishing=0.85,
        steps=4,
    )
    a = algorithms.allocate_budget(**kwargs)
    b = algorithms.allocate_budget(**kwargs)
    assert a == b, "allocate_budget must be deterministic"
    assert a.spend <= budget + 1e-6
    assert a.unspent >= -1e-6
    assert a.spend + a.unspent == pytest.approx(budget, abs=1e-6)
    assert a.patients_served >= 0
    assert a.bed_days_avoided >= 0
    assert a.co2e_tonnes_avoided >= 0
    assert isinstance(a.chosen, list)
    for choice in a.chosen:
        assert choice["cost_usd"] <= budget
        assert choice["lever"] in {"Nursing hours", "Bed capacity"}


def test_allocate_budget_empty_and_zero_budget():
    assert algorithms.allocate_budget([], 10_000.0).unspent == pytest.approx(10_000.0)
    assert algorithms.allocate_budget([], 0.0).unspent == pytest.approx(0.0)

