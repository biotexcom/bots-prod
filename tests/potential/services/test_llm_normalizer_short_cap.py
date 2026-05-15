"""Phase S31 — `_SHORT_MAX` post-LLM clamp bumped 25 → 35.

The LLM normalizer's post-LLM `_clamp(value, _SHORT_MAX)` truncates the
LLM-emitted summary to `_SHORT_MAX` characters. After S31 the cap is 35.
The Pydantic Field on `NormalizedResult.short_*` also caps at 35.
"""

from __future__ import annotations

from potential.services import llm_normalizer
from potential.services.llm_normalizer import _SHORT_MAX, _clamp


def test_short_max_constant_is_35() -> None:
    assert _SHORT_MAX == 35


def test_clamp_truncates_to_short_max() -> None:
    long = "x" * 40
    out = _clamp(long, _SHORT_MAX)
    assert len(out) == 35


def test_clamp_strips_trailing_whitespace_after_truncate() -> None:
    value = "x" * 33 + "  trailing"
    out = _clamp(value, _SHORT_MAX)
    assert not out.endswith(" ")
    assert len(out) <= 35


def test_failure_fallback_uses_35_char_cap() -> None:
    result = llm_normalizer._failure_fallback("y" * 40, "ru", category="content")
    assert len(result.short_ru) == 35
    assert len(result.short_uz) == 35
