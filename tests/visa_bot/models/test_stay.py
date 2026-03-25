"""Tests for Stay model."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.enums import Country, StaySource
from visa_bot.models.stay import Stay

_NOW = datetime(2026, 3, 25, 12, 0, 0)


def _make_stay(**overrides) -> Stay:
    defaults = {
        "id": UUID("bbbbbbbb-1111-2222-3333-444444444444"),
        "girl_id": UUID("12345678-1234-1234-1234-123456789abc"),
        "passport_id": UUID("aaaaaaaa-1111-2222-3333-444444444444"),
        "country": Country.UA,
        "entry_date": date(2026, 1, 15),
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Stay.model_validate(defaults)


class TestStayCreation:
    def test_minimal_fields(self) -> None:
        stay = _make_stay()
        assert stay.country == Country.UA
        assert stay.entry_date == date(2026, 1, 15)

    def test_defaults(self) -> None:
        stay = _make_stay()
        assert stay.exit_date is None
        assert stay.source == StaySource.MANUAL
        assert stay.file_id is None

    def test_with_exit_date(self) -> None:
        stay = _make_stay(exit_date=date(2026, 3, 10))
        assert stay.exit_date == date(2026, 3, 10)

    def test_photo_source(self) -> None:
        stay = _make_stay(source=StaySource.PHOTO, file_id="AgAC...")
        assert stay.source == StaySource.PHOTO

    def test_enum_coercion(self) -> None:
        stay = _make_stay(country="md", source="photo")
        assert stay.country == Country.MD
        assert stay.source == StaySource.PHOTO


class TestStayFrozen:
    def test_immutable(self) -> None:
        stay = _make_stay()
        with pytest.raises(ValidationError):
            stay.exit_date = date(2026, 4, 1)
