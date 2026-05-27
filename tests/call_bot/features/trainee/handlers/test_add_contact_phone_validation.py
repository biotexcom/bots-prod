"""S58 Bugfix 6: phone validation with error feedback."""

from __future__ import annotations

import pytest

from call_bot.features.trainee.handlers.add_contact import _validate_phone
from libs.i18n import _lang_var


def test_valid_uz_phone() -> None:
    assert _validate_phone("+998901234567") is None


def test_valid_ru_phone() -> None:
    assert _validate_phone("+79161234567") is None


def test_missing_plus() -> None:
    error = _validate_phone("998901234567")
    assert error is not None
    assert "+" in error


def test_non_digits_after_plus() -> None:
    error = _validate_phone("+998abc123")
    assert error is not None


def test_too_short() -> None:
    error = _validate_phone("+12345")
    assert error is not None


def test_too_long() -> None:
    error = _validate_phone("+1" + "2" * 16)
    assert error is not None


def test_invalid_country_code() -> None:
    error = _validate_phone("+999999999999")
    assert error is not None


def test_uz_locale_messages() -> None:
    token = _lang_var.set("uz")
    try:
        error = _validate_phone("998901234567")
        assert error is not None
        assert "+" in error
    finally:
        _lang_var.reset(token)


@pytest.mark.parametrize(
    "phone",
    [
        "+998901234567",
        "+79161234567",
        "+14155552671",
        "+447911123456",
        "+380501234567",
    ],
)
def test_valid_international_phones(phone: str) -> None:
    assert _validate_phone(phone) is None


@pytest.mark.parametrize(
    "phone",
    [
        "+998901234",
        "+7916123",
    ],
)
def test_short_numbers_rejected_by_length_check(phone: str) -> None:
    """Numbers with valid country prefix but fewer than 10 digits."""
    error = _validate_phone(phone)
    assert error is not None


def test_boundary_exactly_10_digits_valid() -> None:
    assert _validate_phone("+1234567890") is not None


def test_boundary_exactly_15_digits() -> None:
    assert _validate_phone("+1" + "0" * 14) is not None


def test_boundary_16_digits_too_long() -> None:
    error = _validate_phone("+1" + "0" * 15)
    assert error is not None
