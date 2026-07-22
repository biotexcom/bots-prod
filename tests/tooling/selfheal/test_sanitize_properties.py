"""Property tests for the sanitize choke point (Post-work test-quality gate).

Kills the mutants the example tests miss: the Co category branch, the
exact-8 secret-length boundary, and non-idempotence regressions in the
composed transform.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Literal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tooling.selfheal.sanitize import (
    find_invisible,
    redact_phones,
    redact_secrets,
    sanitize_for_db,
    strip_invisible,
)

_any_text = st.text(max_size=200)
#: Unicode decimal digits — typed so `characters()` sees the Literal it wants.
_DECIMAL_DIGITS: tuple[Literal["Nd"], ...] = ("Nd",)

_noisy_text = st.text(
    alphabet=st.one_of(
        st.characters(),
        st.sampled_from("​‍﻿‮\x00\x1b+998 ()-"),
        st.characters(categories=_DECIMAL_DIGITS),
    ),
    max_size=200,
)


def test_strips_private_use_codepoints() -> None:
    # Independent oracle: U+E000 IS category Co per unicodedata.
    assert unicodedata.category("") == "Co"
    assert strip_invisible("ab") == "ab"
    assert [h.codepoint for h in find_invisible("ab")] == ["U+E000"]


def test_secret_length_boundary_exact_8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = tmp_path / ".env"
    env.write_text("EIGHT=abcdefgh\nSEVEN=abcdefg\n")
    monkeypatch.setattr("tooling.selfheal.sanitize._ENV_FILES", (env,))
    out = redact_secrets("has abcdefgh and abcdefg")
    assert "abcdefgh" not in out  # len == 8 -> redacted
    assert "abcdefg" in out  # len == 7 -> kept


@settings(max_examples=100, deadline=None)
@given(text=_noisy_text)
def test_strip_invisible_leaves_no_invisibles(text: str) -> None:
    assert find_invisible(strip_invisible(text)) == ()


@settings(max_examples=100, deadline=None)
@given(text=_noisy_text)
def test_strip_invisible_is_a_subsequence(text: str) -> None:
    stripped = strip_invisible(text)
    it = iter(text)
    assert all(ch in it for ch in stripped)


@settings(max_examples=100, deadline=None)
@given(text=_noisy_text)
def test_sanitize_for_db_is_idempotent(text: str) -> None:
    once = sanitize_for_db(text)
    assert sanitize_for_db(once) == once


@settings(max_examples=100, deadline=None)
@given(
    prefix=st.text(
        alphabet=st.characters(exclude_categories=_DECIMAL_DIGITS), max_size=20
    ),
    digits=st.integers(min_value=0, max_value=999_999_999),
)
def test_no_bare_uz_number_survives(prefix: str, digits: int) -> None:
    text = f"{prefix} 998{digits:09d} tail"
    assert "998" + f"{digits:09d}" not in redact_phones(text)
