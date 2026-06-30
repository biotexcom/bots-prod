"""Drift-lock — `_drain_all_renders` MUST drain sub_donor_verdict renders.

Per `.claude/rules/testing.md §21`, every new fire_and_forget_*_render
module needs to be wired manually into `_drain_all_renders`.
"""

from __future__ import annotations

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]


def test_drain_all_renders_includes_sub_donor_verdict() -> None:
    client_py = PROJECT_ROOT / "tests" / "mock_server" / "client.py"
    src = client_py.read_text()
    assert re.search(
        r"from apps\.potential\.features\.potential_pipeline\.render"
        r"\.sub_donor_verdict import \(\s*"
        r"\s*drain_pending_sub_donor_verdict_renders,?\s*\)",
        src,
    )
    assert "await drain_pending_sub_donor_verdict_renders()" in src
