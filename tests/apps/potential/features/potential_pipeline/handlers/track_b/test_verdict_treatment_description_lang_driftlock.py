"""Drift-lock: verdict_treatment must derive description_lang, not hardcode 'ru'."""

from __future__ import annotations

import re
from pathlib import Path

_SRC = Path(
    "apps/potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py"
)


def test_description_lang_is_derived_not_hardcoded() -> None:
    text = _SRC.read_text(encoding="utf-8")
    assert 'description_lang="ru"' not in text
    assert 'description_lang="uz"' not in text
    assert re.search(r"description_lang=current_lang\(\)", text)


def test_consumer_passes_derived_lang_to_recorder() -> None:
    # Stage 2 must forward the manager's UI language into the recorded event, not
    # hardcode it: `original_lang=description_lang` (where description_lang is the
    # FSM value written by stage 1). Guards the other half of Bug 2 — a regression
    # pinning `original_lang="ru"` at the recorder call would lose UZ attribution.
    text = _SRC.read_text(encoding="utf-8")
    assert 'original_lang="ru"' not in text
    assert 'original_lang="uz"' not in text
    assert re.search(r"original_lang=description_lang\b", text)
