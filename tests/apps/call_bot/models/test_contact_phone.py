"""Tests for ContactPhone model and primary_phone helper."""

import pytest
from pydantic import ValidationError

from apps.call_bot.models.contact_phone import ContactPhone, primary_phone


def _phone(phone: str = "+79001234567", *, is_primary: bool = False) -> ContactPhone:
    return ContactPhone.model_validate(
        {
            "id": 1,
            "contact_id": 42,
            "phone": phone,
            "is_primary": is_primary,
            "created_at": "2026-04-04T12:00:00+00:00",
        }
    )


class TestContactPhone:
    def test_from_db_row(self) -> None:
        phone = ContactPhone.model_validate(
            {
                "id": 1,
                "contact_id": 42,
                "phone": "+998901234567",
                "country_code": "UZ",
                "is_primary": True,
                "has_telegram": False,
                "telegram_username": None,
                "has_whatsapp": False,
                "created_at": "2026-04-04T12:00:00+00:00",
            }
        )
        assert phone.id == 1
        assert phone.contact_id == 42
        assert phone.phone == "+998901234567"
        assert phone.country_code == "UZ"
        assert phone.is_primary is True

    def test_frozen(self) -> None:
        phone = _phone()
        with pytest.raises(ValidationError):
            phone.phone = "+7777"  # type: ignore[misc]

    def test_defaults(self) -> None:
        phone = ContactPhone.model_validate(
            {
                "id": 1,
                "contact_id": 42,
                "phone": "+998901234567",
                "created_at": "2026-04-04T12:00:00+00:00",
            }
        )
        assert phone.country_code == "UZ"
        assert phone.is_primary is False
        assert phone.has_telegram is False
        assert phone.has_whatsapp is False
        assert phone.telegram_username is None


class TestPrimaryPhone:
    """Tests for primary_phone() helper."""

    def test_returns_primary(self) -> None:
        phones = [
            _phone("+79001111111"),
            _phone("+79002222222", is_primary=True),
            _phone("+79003333333"),
        ]
        assert primary_phone(phones) == "+79002222222"

    def test_falls_back_to_first_when_no_primary(self) -> None:
        phones = [
            _phone("+79001111111"),
            _phone("+79002222222"),
        ]
        assert primary_phone(phones) == "+79001111111"

    def test_empty_list_returns_empty_string(self) -> None:
        assert primary_phone([]) == ""
