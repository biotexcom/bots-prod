"""The harvested trigger banks — 80 written questions, rescued from deletion.

Three of the four sat inside `~/.claude/skills/*-workspace/` directories that
f7b B6 deletes, and the fourth in gitignored `others/`. They were written when
someone last measured skill triggering, and nothing else on this estate has
them. This module is the guard that they stay well-formed once rescued.
"""

from __future__ import annotations

import json
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
_BANK_DIR = _REPO_ROOT / "tooling/skills/trigger_bank/banks"


def test_every_bank_is_a_list_of_question_rows() -> None:
    banks = sorted(_BANK_DIR.glob("*.json"))

    assert [b.stem for b in banks] == [
        "docker-patterns",
        "dry",
        "python-layered-architecture",
        "redis-patterns",
    ]
    total = 0
    for bank in banks:
        rows = json.loads(bank.read_text(encoding="utf-8"))
        assert len(rows) == 20, f"{bank.name}: banks are 20 questions each"
        for row in rows:
            assert set(row) == {"query", "should_trigger"}
            assert isinstance(row["query"], str) and row["query"].strip()
            assert isinstance(row["should_trigger"], bool)
        total += len(rows)
    assert total == 80


def test_the_retirement_map_is_the_single_source_of_names() -> None:
    """A4.3 / grill 7: the description-union guard's name list must come from
    ONE source of truth, or it goes stale-green the first time a name changes
    and nobody updates the copy inside the test."""
    data = json.loads(
        (_BANK_DIR.parent / "retired.json").read_text(encoding="utf-8")
    )

    assert data["version"] == 1
    assert isinstance(data["retired"], list)
    for row in data["retired"]:
        assert set(row) >= {"name", "group", "triggers"}
        assert row["triggers"], f"{row['name']}: a retirement with no triggers"
