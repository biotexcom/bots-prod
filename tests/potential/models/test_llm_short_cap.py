"""Phase S31 — `short_*` cap bumped from 25 to 35 chars."""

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


def test_short_ru_accepts_35_chars() -> None:
    r = _make(short_ru="x" * 35)
    assert len(r.short_ru) == 35


def test_short_uz_accepts_35_chars() -> None:
    r = _make(short_uz="x" * 35)
    assert len(r.short_uz) == 35


def test_short_ru_rejects_36_chars() -> None:
    with pytest.raises(ValidationError):
        _make(short_ru="x" * 36)


def test_short_uz_rejects_36_chars() -> None:
    with pytest.raises(ValidationError):
        _make(short_uz="x" * 36)
