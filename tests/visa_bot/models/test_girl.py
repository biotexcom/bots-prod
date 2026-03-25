"""Tests for Girl model."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.enums import Country, FinishReason, GirlStatus
from visa_bot.models.girl import Girl

_NOW = datetime(2026, 3, 25, 12, 0, 0)
_GIRL_ID = UUID("12345678-1234-1234-1234-123456789abc")


def _make_girl(**overrides) -> Girl:
    defaults = {
        "id": _GIRL_ID,
        "first_name": "Анна",
        "last_name": "Иванова",
        "date_of_birth": date(1995, 5, 15),
        "current_country": Country.UA,
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Girl.model_validate(defaults)


class TestGirlCreation:
    def test_minimal_fields(self) -> None:
        girl = _make_girl()
        assert girl.id == _GIRL_ID
        assert girl.first_name == "Анна"
        assert girl.last_name == "Иванова"
        assert girl.date_of_birth == date(1995, 5, 15)
        assert girl.current_country == Country.UA
        assert girl.created_at == _NOW

    def test_defaults_for_nullable_fields(self) -> None:
        girl = _make_girl()
        assert girl.patronymic is None
        assert girl.status == GirlStatus.ACTIVE
        assert girl.finish_reason is None
        assert girl.finished_at is None
        assert girl.available_from is None
        assert girl.can_return is None
        assert girl.no_return_reason is None

    def test_all_fields(self) -> None:
        girl = _make_girl(
            patronymic="Петровна",
            status=GirlStatus.PAUSED,
            finish_reason=FinishReason.PAUSED,
            finished_at=date(2026, 3, 1),
            available_from=date(2026, 6, 1),
            can_return=True,
            no_return_reason=None,
        )
        assert girl.patronymic == "Петровна"
        assert girl.status == GirlStatus.PAUSED
        assert girl.finish_reason == FinishReason.PAUSED

    def test_enum_coercion_from_string(self) -> None:
        girl = _make_girl(status="archived", current_country="md")
        assert girl.status == GirlStatus.ARCHIVED
        assert girl.current_country == Country.MD


class TestGirlFrozen:
    def test_immutable(self) -> None:
        girl = _make_girl()
        with pytest.raises(ValidationError):
            girl.first_name = "Другое"
