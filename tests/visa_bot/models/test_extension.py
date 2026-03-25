"""Tests for Extension model."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.enums import Country, ExtensionType
from visa_bot.models.extension import Extension

_NOW = datetime(2026, 3, 25, 12, 0, 0)


def _make_extension(**overrides) -> Extension:
    defaults = {
        "id": UUID("cccccccc-1111-2222-3333-444444444444"),
        "girl_id": UUID("12345678-1234-1234-1234-123456789abc"),
        "passport_id": UUID("aaaaaaaa-1111-2222-3333-444444444444"),
        "country": Country.UA,
        "type": ExtensionType.DMS_EXTENSION,
        "end_date": date(2026, 6, 15),
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Extension.model_validate(defaults)


class TestExtensionCreation:
    def test_dms_extension(self) -> None:
        ext = _make_extension()
        assert ext.type == ExtensionType.DMS_EXTENSION
        assert ext.country == Country.UA

    def test_deportation(self) -> None:
        ext = _make_extension(type=ExtensionType.DEPORTATION)
        assert ext.type == ExtensionType.DEPORTATION

    def test_residence_permit(self) -> None:
        ext = _make_extension(type=ExtensionType.RESIDENCE_PERMIT)
        assert ext.type == ExtensionType.RESIDENCE_PERMIT

    def test_defaults(self) -> None:
        ext = _make_extension()
        assert ext.file_id is None

    def test_enum_coercion(self) -> None:
        ext = _make_extension(type="deportation")
        assert ext.type == ExtensionType.DEPORTATION


class TestExtensionFrozen:
    def test_immutable(self) -> None:
        ext = _make_extension()
        with pytest.raises(ValidationError):
            ext.end_date = date(2026, 7, 1)
