"""Drift-lock (§11.1): no 'trainee'/'тренер' in any manager SKILL source
(`ai/.../SKILL.md`) or the assistant brain — those are what the assistant reads
and would echo to the manager. The CODE role token `trainee` is out of scope
(not grepped)."""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_QA = _ROOT / "ai" / "surfaces" / "qa-assistant"
_SKILL_PROJECTS = ("call", "potential", "qa", "webapp", "ad_telegram", "lab")
_WORD = re.compile(r"\b(trainee|тренер\w*)\b", re.IGNORECASE)


def _skill_sources() -> list[Path]:
    paths: list[Path] = []
    for proj in _SKILL_PROJECTS:
        paths.extend(sorted((_QA / proj / "skills").glob("*/SKILL.md")))
    assert paths, "no SKILL.md sources found — retarget glob is wrong"  # floor (R3)
    paths.append(_ROOT / "ai" / "surfaces" / "qa-assistant" / "CLAUDE.md")
    return paths


def test_no_trainee_word_in_skill_sources() -> None:
    offenders = [
        str(p.relative_to(_ROOT))
        for p in _skill_sources()
        if p.exists() and _WORD.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == [], f"'trainee'/'тренер' leaked into skill sources: {offenders}"
