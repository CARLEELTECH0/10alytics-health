"""Shared pytest fixtures for MEDINE docs/tests.

No ``src/`` edits. ``sys.path`` is fixed before importing MEDINE modules because
``out/analysis.pkl`` contains objects produced by modules under ``src/`` and the
pickle needs ``sys.path.insert(0, "src")``.
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUT = ROOT / "out"

# Must happen before pickle.load and before importing algorithms/service/inventory.
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


@pytest.fixture(scope="session")
def bundle() -> dict:
    """Load ``out/analysis.pkl`` once for the whole test session.

    Skips with a clear message if the generated pipeline bundle is absent.
    First run ``./.venv/bin/python src/pipeline.py`` (or ``python src/pipeline.py``)
    to create ``out/analysis.pkl``; ``src/`` is never edited to make tests pass.
    """
    pkl = OUT / "analysis.pkl"
    if not pkl.exists():
        pytest.skip(
            f"MEDINE pipeline bundle missing: {pkl} not found. "
            "Run `./.venv/bin/python src/pipeline.py` first; `out/` is gitignored. "
            "sys.path.insert(0, 'src') is applied by tests/conftest.py before pickle.load."
        )
    with pkl.open("rb") as fh:
        return pickle.load(fh)
