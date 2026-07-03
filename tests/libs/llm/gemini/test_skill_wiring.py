from __future__ import annotations

from pathlib import Path

import pytest

# Both skills wire the cross-vendor review, but with different force: dev-design
# keeps it "advisory, optional", dev-plan made it MANDATORY (owner, 2026-07-03).
# The shared marker is the phrase common to both; the gemini_review tool + the
# cost ledger below are the real wiring guards.
_SENTINEL = "Gemini review"
_SKILLS = [
    Path(".claude/skills/dev-design/SKILL.md"),
    Path(".claude/skills/dev-plan/SKILL.md"),
]


@pytest.mark.parametrize("path", _SKILLS, ids=lambda p: p.parent.name)
def test_skill_carries_gemini_wiring(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert _SENTINEL in text
    assert "gemini_review" in text
    assert "docs/development/gemini-costs.csv" in text
