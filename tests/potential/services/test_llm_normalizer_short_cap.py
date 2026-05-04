"""Phase S14 §1.5 — `_SHORT_MAX` post-LLM clamp bumped 20 → 25.

The LLM normalizer's post-LLM `_clamp(value, _SHORT_MAX)` truncates the
LLM-emitted summary to `_SHORT_MAX` characters. After S14 the cap is 25
(was 20 in S11–S13). The Pydantic Field on `NormalizedResult.short_*`
also caps at 25 (see `tests/potential/models/test_llm_short_cap.py`).
"""

from __future__ import annotations

from potential.services import llm_normalizer
from potential.services.llm_normalizer import _SHORT_MAX, _clamp


def test_short_max_constant_is_25() -> None:
    assert _SHORT_MAX == 25


def test_clamp_truncates_to_short_max() -> None:
    long = "x" * 30
    out = _clamp(long, _SHORT_MAX)
    assert len(out) == 25


def test_clamp_strips_trailing_whitespace_after_truncate() -> None:
    # 23 'x' + 2 trailing spaces would clamp to 25 then rstrip back to 23.
    value = "x" * 23 + "  trailing"
    out = _clamp(value, _SHORT_MAX)
    assert not out.endswith(" ")
    assert len(out) <= 25


def test_failure_fallback_uses_25_char_cap() -> None:
    # `_failure_fallback` falls back to `text[:_SHORT_MAX]` — verify it now
    # accepts up to 25 chars.
    result = llm_normalizer._failure_fallback("y" * 30, "ru", category="content")
    assert len(result.short_ru) == 25
    assert len(result.short_uz) == 25
