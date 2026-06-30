from __future__ import annotations

import pathlib

_BRAIN = (
    pathlib.Path(__file__).resolve().parents[2]
    / "ai/surfaces/qa-assistant/CLAUDE.md"
).read_text(encoding="utf-8")


def test_brain_routes_aggregates_to_counts_tool() -> None:
    assert "potential_counts" in _BRAIN


def test_brain_has_manager_resolution_rule() -> None:
    # Resolve a typed name against the roster BEFORE saying "not found".
    low = _BRAIN.lower()
    assert "roster" in low or "every active manager" in low
    assert "not found" in low  # the "never say not found without checking" rule
