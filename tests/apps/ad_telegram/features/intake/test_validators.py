"""Unit tests for the pure intake validators (name + phone).

These pin the boundary/rejection rules of ``_validate_name`` and
``_validate_phone`` so a mutation that loosens length bounds, drops the
"at least one letter" rule, or accepts a name containing digits is caught.
"""

from __future__ import annotations

import pytest

from apps.ad_telegram.features.intake.handlers import _validate_name, _validate_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Гулнора", "Гулнора"),  # plain
        ("гулнора", "Гулнора"),  # .title() casing
        ("анна-мария", "Анна-Мария"),  # dash allowed
        ("o'tkir", "O'Tkir"),  # apostrophe allowed
        ("  Сабина  ", "Сабина"),  # surrounding whitespace stripped
        ("ab", "Ab"),  # lower length boundary (len == 2)
        ("Я" * 60, "Я" + "я" * 59),  # upper length boundary (len == 60), .title()
    ],
)
def test_validate_name_accepts(raw: str, expected: str) -> None:
    result = _validate_name(raw)
    assert result.ok is True
    assert result.value == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",  # empty
        "Я",  # one char — below min
        "Я" * 61,  # 61 chars — above max
        "Анна2",  # contains a digit
        "Анна!",  # contains punctuation outside the allowed set
        "---",  # only allowed punctuation, no letter at all
        "  '  ",  # whitespace + apostrophe, no letter
    ],
)
def test_validate_name_rejects(raw: str) -> None:
    result = _validate_name(raw)
    assert result.ok is False


def test_validate_phone_accepts_uz_number() -> None:
    result = _validate_phone("998 90 123 45 67")
    assert result.ok is True
    assert result.value.startswith("+998")


def test_validate_phone_rejects_foreign_number() -> None:
    result = _validate_phone("+79161234567")
    assert result.ok is False
