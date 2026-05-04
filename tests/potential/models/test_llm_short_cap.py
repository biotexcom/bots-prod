"""Phase S14 §1.5 — `short_*` cap bumped from 20 to 25 chars.

The horizontal budget on the main card grew (S14 moves «short» onto its own
line in the track-state block), so the LLM contract caps short summaries at
25 characters instead of the S11–S13 20-char cap.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from potential.models.llm import NormalizedResult


def _make(short_ru: str = "x", short_uz: str = "x") -> NormalizedResult:
    return NormalizedResult(
        short_ru=short_ru,
        short_uz=short_uz,
        full_ru="…",
        full_uz="…",
        original_lang="ru",
        normalized_by_llm=True,
    )


def test_short_ru_accepts_25_chars() -> None:
    r = _make(short_ru="x" * 25)
    assert len(r.short_ru) == 25


def test_short_uz_accepts_25_chars() -> None:
    r = _make(short_uz="x" * 25)
    assert len(r.short_uz) == 25


def test_short_ru_rejects_26_chars() -> None:
    with pytest.raises(ValidationError):
        _make(short_ru="x" * 26)


def test_short_uz_rejects_26_chars() -> None:
    with pytest.raises(ValidationError):
        _make(short_uz="x" * 26)
