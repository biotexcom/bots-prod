"""Drift-lock: the normalizer prompt must NOT instruct a confirmation suffix.

Bug #3 approach B — the model outputs ONLY the normalized text; the bot renders
the «Подтверждаешь?» prompt as its own UI line. If a future edit re-introduces
the instruction, this test goes red.
"""

from __future__ import annotations

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2] / "potential-normalizer"
_CLAUDE_MD = _ROOT / "CLAUDE.md"
_FORMATTING = _ROOT / ".claude" / "rules" / "potential-normalizer-formatting.md"
_EXAMPLES = _ROOT / ".claude" / "rules" / "potential-normalizer-examples.md"


def test_claude_md_does_not_instruct_confirmation_suffix() -> None:
    text = _CLAUDE_MD.read_text(encoding="utf-8")
    assert "End every normalized text with" not in text
    assert "Добавил к лечению. Подтверждаешь?" not in text


def test_formatting_rule_drops_bold_confirmation_line() -> None:
    text = _FORMATTING.read_text(encoding="utf-8")
    assert "confirmation line at the end is always" not in text


def test_examples_contain_no_confirmation_line() -> None:
    text = _EXAMPLES.read_text(encoding="utf-8")
    assert "Подтверждаешь?" not in text
    assert "Tasdiqlaysizmi?" not in text
