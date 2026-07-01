from __future__ import annotations

from pathlib import Path

import pytest

_SENTINEL = "Independent Gemini review (advisory, optional)"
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
