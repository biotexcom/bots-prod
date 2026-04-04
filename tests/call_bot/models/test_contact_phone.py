"""Tests for ContactPhone model."""

from call_bot.models.contact_phone import ContactPhone


class TestContactPhone:
    def test_from_db_row(self) -> None:
        phone = ContactPhone.model_validate({
            "id": 1,
            "contact_id": 42,
            "phone": "+998901234567",
            "country_code": "UZ",
            "is_primary": True,
            "has_telegram": False,
            "telegram_username": None,
            "has_whatsapp": False,
            "created_at": "2026-04-04T12:00:00+00:00",
        })
        assert phone.id == 1
        assert phone.contact_id == 42
        assert phone.phone == "+998901234567"
        assert phone.country_code == "UZ"
        assert phone.is_primary is True

    def test_frozen(self) -> None:
        phone = ContactPhone.model_validate({
            "id": 1,
            "contact_id": 42,
            "phone": "+998901234567",
            "country_code": "UZ",
            "is_primary": True,
            "has_telegram": False,
            "telegram_username": None,
            "has_whatsapp": False,
            "created_at": "2026-04-04T12:00:00+00:00",
        })
        import pytest
        with pytest.raises(Exception):  # ValidationError for frozen
            phone.phone = "+7777"  # type: ignore[misc]

    def test_defaults(self) -> None:
        phone = ContactPhone.model_validate({
            "id": 1,
            "contact_id": 42,
            "phone": "+998901234567",
            "created_at": "2026-04-04T12:00:00+00:00",
        })
        assert phone.country_code == "UZ"
        assert phone.is_primary is False
        assert phone.has_telegram is False
        assert phone.has_whatsapp is False
        assert phone.telegram_username is None
