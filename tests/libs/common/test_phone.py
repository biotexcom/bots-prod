"""Unit + property tests for libs.common.phone."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from libs.common.phone import normalize_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("+998901234567", "998901234567"),
        ("998 90 123 45 67", "998901234567"),
        ("+998-90-123-45-67", "998901234567"),
        ("90 123 45 67", "901234567"),
        ("998901234567", "998901234567"),
    ],
)
def test_normalize_phone_strips_plus_space_dash(raw: str, expected: str) -> None:
    assert normalize_phone(raw) == expected


def test_normalize_phone_is_idempotent() -> None:
    once = normalize_phone("+998 90-123-45-67")
    assert normalize_phone(once) == once


@given(st.text(alphabet="+0123456789 -", max_size=30))
def test_normalize_phone_never_keeps_plus_space_dash_and_is_idempotent(raw: str) -> None:
    out = normalize_phone(raw)
    assert " " not in out
    assert "-" not in out
    assert not out.startswith("+")
    assert normalize_phone(out) == out
