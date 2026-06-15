from __future__ import annotations

import pathlib
import re

_BRAIN = (
    pathlib.Path(__file__).resolve().parents[2] / "docs/qa/system/assistant-claude.md"
)

# Cyrillic must NOT appear in the brain — it is a fully-English instruction file;
# the assistant produces RU/UZ replies (incl. the refusal) itself at runtime.
_CYRILLIC = re.compile(r"[Ѐ-ӿ]")


def test_brain_lists_four_topics_in_english() -> None:
    text = _BRAIN.read_text(encoding="utf-8")
    assert "exactly two features" not in text
    for topic in ("Calling", "Potential", "Ads", "Form"):
        assert topic in text


def test_brain_is_fully_english_no_cyrillic() -> None:
    text = _BRAIN.read_text(encoding="utf-8")
    offenders = [line for line in text.splitlines() if _CYRILLIC.search(line)]
    assert offenders == [], f"brain must be fully English, found Cyrillic: {offenders}"


def test_refusal_is_a_runtime_instruction_not_a_hardcoded_pair() -> None:
    text = _BRAIN.read_text(encoding="utf-8")
    # the refusal is now an English instruction to answer in the manager's
    # language — no hardcoded RU/UZ string
    assert "refuse IN THE MANAGER'S LANGUAGE" in text
