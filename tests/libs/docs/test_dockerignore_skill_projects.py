"""Drift-lock: the ai/ brain tree ships in the Docker build context (no ignore
pattern matches it) and carries all four surface brains."""

from __future__ import annotations

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def test_ai_tree_not_ignored_by_dockerignore() -> None:
    lines = [ln.strip() for ln in (_ROOT / ".dockerignore").read_text().splitlines()]
    assert "ai" not in lines and "ai/" not in lines, "ai/ must reach the build context"


def test_ai_tree_has_the_four_surfaces() -> None:
    ai = _ROOT / "ai"
    for rel in (
        "surfaces/potential-normalizer/CLAUDE.md",
        "surfaces/lab-operator/CLAUDE.md",
        "surfaces/qa-assistant/CLAUDE.md",
        "mcp/document-reader/CLAUDE.md",
    ):
        assert (ai / rel).is_file(), f"missing {rel}"
