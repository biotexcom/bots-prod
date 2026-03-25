"""Tests for Passport model."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.passport import Passport

_NOW = datetime(2026, 3, 25, 12, 0, 0)
_PASSPORT_ID = UUID("aaaaaaaa-1111-2222-3333-444444444444")
_GIRL_ID = UUID("12345678-1234-1234-1234-123456789abc")


def _make_passport(**overrides) -> Passport:
    defaults = {
        "id": _PASSPORT_ID,
        "girl_id": _GIRL_ID,
        "passport_number": "FE123456",
        "full_name": "IVANOVA ANNA",
        "valid_until": date(2030, 5, 15),
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Passport.model_validate(defaults)


class TestPassportCreation:
    def test_minimal_fields(self) -> None:
        p = _make_passport()
        assert p.id == _PASSPORT_ID
        assert p.girl_id == _GIRL_ID
        assert p.passport_number == "FE123456"
        assert p.full_name == "IVANOVA ANNA"
        assert p.valid_until == date(2030, 5, 15)

    def test_defaults(self) -> None:
        p = _make_passport()
        assert p.is_current is True
        assert p.file_id is None

    def test_with_file_id(self) -> None:
        p = _make_passport(file_id="AgACAgIAAxkBAAI...")
        assert p.file_id == "AgACAgIAAxkBAAI..."

    def test_is_current_false(self) -> None:
        p = _make_passport(is_current=False)
        assert p.is_current is False


class TestPassportFrozen:
    def test_immutable(self) -> None:
        p = _make_passport()
        with pytest.raises(ValidationError):
            p.passport_number = "NEW123"
