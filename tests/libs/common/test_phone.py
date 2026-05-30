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


import phonenumbers
from phonenumbers import PhoneNumberType

from libs.common.phone import parse_uz_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("901234567", "+998901234567"),
        ("+998901234567", "+998901234567"),
        ("998901234567", "+998901234567"),
        ("90 123 45 67", "+998901234567"),
        ("+998 90 123 45 67", "+998901234567"),
        ("+998331234567", "+998331234567"),
        ("+998771234567", "+998771234567"),
        ("+998951234567", "+998951234567"),
        ("+998881234567", "+998881234567"),
    ],
)
def test_parse_uz_phone_accepts_uz_mobiles(raw: str, expected: str) -> None:
    assert parse_uz_phone(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "712345678",       # Tashkent landline (FIXED_LINE)
        "+998712007007",   # Tashkent landline
        "+79161234567",    # foreign (country_code 7)
        "79161234567",     # invalid as UZ
        "12345",           # too short
        "",                # empty
        "garbage",         # non-numeric
        "   ",             # whitespace only
    ],
)
def test_parse_uz_phone_rejects_non_uz_mobile(raw: str) -> None:
    assert parse_uz_phone(raw) is None


def test_parse_uz_phone_accepts_fixed_line_or_mobile_type(monkeypatch) -> None:
    """P4: ambiguous FIXED_LINE_OR_MOBILE must be accepted, not rejected."""
    import libs.common.phone as phone_mod

    monkeypatch.setattr(
        phone_mod.phonenumbers,
        "number_type",
        lambda _parsed: PhoneNumberType.FIXED_LINE_OR_MOBILE,
    )
    assert parse_uz_phone("+998901234567") == "+998901234567"


@given(st.text(alphabet="+0123456789 -()", max_size=25))
def test_parse_uz_phone_never_raises(raw: str) -> None:
    result = parse_uz_phone(raw)
    assert result is None or result.startswith("+998")
