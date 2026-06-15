from __future__ import annotations

import pathlib

_BRAIN = pathlib.Path(__file__).resolve().parents[2] / "docs/qa/system/assistant-claude.md"


def test_brain_lists_four_topics():
    text = _BRAIN.read_text(encoding="utf-8")
    assert "exactly two features" not in text
    for topic in ("Обзвон", "Потенциальные", "Реклама", "Анкета"):
        assert topic in text


def test_refusal_phrase_updated():
    text = _BRAIN.read_text(encoding="utf-8")
    # the refusal RU/UZ pair now mentions the wider scope, not only two features
    assert "только про Обзвон и Потенциальные" not in text
    assert "Рекламу и Анкету" in text
