"""Unit + property tests for libs.core.phone."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from libs.core.phone import (
    SUPPORTED_COUNTRIES,
    ParsedPhone,
    PhoneFormError,
    has_uz_number,
    normalize_phone,
    parse_phone_for_form,
    parse_uz_phone,
)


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
def test_normalize_phone_never_keeps_plus_space_dash_and_is_idempotent(
    raw: str,
) -> None:
    out = normalize_phone(raw)
    assert " " not in out
    assert "-" not in out
    assert not out.startswith("+")
    assert normalize_phone(out) == out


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
        # Landline (city/regional) numbers are dialable too — treated identically
        # to mobiles. A "not Uzbek" popup on these was the bug we fixed.
        ("712345678", "+998712345678"),  # Tashkent landline, bare
        ("+998712007007", "+998712007007"),  # Tashkent landline
        ("+998661234500", "+998661234500"),  # Samarkand landline
        ("+998966941920", "+998966941920"),  # operator code 96 (is_possible)
    ],
)
def test_parse_uz_phone_accepts_valid_uz_numbers(raw: str, expected: str) -> None:
    assert parse_uz_phone(raw) == expected


def test_parse_uz_phone_accepts_unknown_operator_code_96() -> None:
    # Code 96 is absent from libphonenumber UZ metadata, so is_valid_number
    # rejected it (the prod bug on contact 7805). is_possible_number accepts
    # any 998-prefixed plausible-length number.
    assert parse_uz_phone("+998966941920") == "+998966941920"


def test_has_uz_number_counts_code_96() -> None:
    assert has_uz_number(["+998966941920"]) is True


@pytest.mark.parametrize(
    "raw",
    [
        "+79161234567",  # foreign (country_code 7)
        "79161234567",  # invalid as UZ
        "12345",  # too short
        "",  # empty
        "garbage",  # non-numeric
        "   ",  # whitespace only
    ],
)
def test_parse_uz_phone_rejects_foreign_and_garbage(raw: str) -> None:
    assert parse_uz_phone(raw) is None


@given(st.text(alphabet="+0123456789 -()", max_size=25))
def test_parse_uz_phone_never_raises(raw: str) -> None:
    result = parse_uz_phone(raw)
    assert result is None or result.startswith("+998")


@pytest.mark.parametrize(
    ("raw", "iso", "national", "e164"),
    [
        ("+998901234567", "UZ", "901234567", "+998901234567"),
        ("998901234567", "UZ", "901234567", "+998901234567"),  # Bug 1: no '+'
        ("901234567", "UZ", "901234567", "+998901234567"),  # bare UZ local
        ("998 90-123-45-67", "UZ", "901234567", "+998901234567"),
        ("+79161234567", "RU", "9161234567", "+79161234567"),
        ("77011234567", "KZ", "7011234567", "+77011234567"),  # KZ via +7 range
        ("+380931234567", "UA", "931234567", "+380931234567"),
        ("+37360123456", "MD", "60123456", "+37360123456"),  # Moldova
        ("+905321234567", "TR", "5321234567", "+905321234567"),  # Turkey (+90)
        ("+996700123456", "KG", "700123456", "+996700123456"),  # Kyrgyzstan
    ],
)
def test_parse_phone_for_form_supported(
    raw: str, iso: str, national: str, e164: str
) -> None:
    result = parse_phone_for_form(raw)
    assert result == ParsedPhone(iso=iso, national=national, e164=e164)


def test_georgian_mobile_is_supported() -> None:
    result = parse_phone_for_form("+995 571 07 85 22")
    assert isinstance(result, ParsedPhone)
    assert result.iso == "GE"
    assert result.national == "571078522"
    assert result.e164 == "+995571078522"


def test_georgian_landline_is_supported() -> None:
    result = parse_phone_for_form("+995 322 12 34 56")
    assert isinstance(result, ParsedPhone)
    assert result.iso == "GE"
    assert result.national == "322123456"


def test_parse_phone_for_form_unsupported_country() -> None:
    # +49 = Germany, a valid number but not one of the 8.
    assert parse_phone_for_form("+4915123456789") is PhoneFormError.UNSUPPORTED_COUNTRY


@pytest.mark.parametrize("raw", ["", "garbage", "+999999999999", "12345", "   "])
def test_parse_phone_for_form_invalid(raw: str) -> None:
    assert parse_phone_for_form(raw) is PhoneFormError.INVALID


def test_has_uz_number() -> None:
    assert has_uz_number(["+998901234567", "+79161234567"]) is True
    assert has_uz_number(["+79161234567", "+380931234567"]) is False
    assert has_uz_number([]) is False


def test_supported_countries_is_the_eight() -> None:
    assert (
        frozenset({"UZ", "KZ", "UA", "MD", "RU", "TR", "KG", "GE"})
        == SUPPORTED_COUNTRIES
    )


@given(st.text(alphabet="+0123456789 -()", max_size=25))
def test_parse_phone_for_form_never_raises(raw: str) -> None:
    result = parse_phone_for_form(raw)
    assert isinstance(result, ParsedPhone) or result in (
        PhoneFormError.INVALID,
        PhoneFormError.UNSUPPORTED_COUNTRY,
    )
