"""Tests for Contact Pydantic model."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from call_bot.models.contact import Contact

_NOW = datetime(2026, 1, 15, 12, 0, 0, tzinfo=UTC)


def _make_contact(**overrides: object) -> Contact:
    """Create a Contact with sensible defaults. Override any field."""
    defaults: dict[str, object] = {
        "id": 1,
        "phone": "+79001234567",
        "name": None,
        "city": None,
        "age": None,
        "height": None,
        "weight": None,
        "children_count": None,
        "cesarean_count": None,
        "blood_type": None,
        "source": None,
        "created_at": _NOW,
        "updated_at": _NOW,
    }
    defaults.update(overrides)
    return Contact.model_validate(defaults)


class TestContactCreation:
    def test_minimal_fields(self) -> None:
        """Contact requires only id, phone, created_at, updated_at."""
        contact = _make_contact()
        assert contact.id == 1
        assert contact.phone == "+79001234567"
        assert contact.created_at == _NOW
        assert contact.updated_at == _NOW

    def test_all_fields(self) -> None:
        """Contact can hold all optional fields."""
        contact = _make_contact(
            name="Ivanova Anna",
            city="Moscow",
            age=28,
            height=170,
            weight=60,
            children_count=1,
            cesarean_count="0",
            blood_type="II+",
            source="manual",
        )
        assert contact.name == "Ivanova Anna"
        assert contact.city == "Moscow"
        assert contact.age == 28
        assert contact.height == 170
        assert contact.weight == 60
        assert contact.children_count == 1
        assert contact.cesarean_count == "0"
        assert contact.blood_type == "II+"
        assert contact.source == "manual"

    def test_optional_fields_default_none(self) -> None:
        """All optional fields default to None."""
        contact = _make_contact()
        assert contact.name is None
        assert contact.city is None
        assert contact.age is None
        assert contact.height is None
        assert contact.weight is None
        assert contact.children_count is None
        assert contact.cesarean_count is None
        assert contact.blood_type is None
        assert contact.source is None
        assert contact.assigned_to is None
        assert contact.assigned_at is None
        assert contact.last_call_status is None


class TestContactAssignmentFields:
    def test_assigned_fields_with_values(self) -> None:
        """Contact accepts assignment fields."""
        contact = _make_contact(
            assigned_to=123456789,
            assigned_at=_NOW,
            last_call_status="ANSWER",
        )
        assert contact.assigned_to == 123456789
        assert contact.assigned_at == _NOW
        assert contact.last_call_status == "ANSWER"

    def test_assigned_at_parses_iso_string(self) -> None:
        """assigned_at parses ISO datetime strings from Supabase."""
        contact = _make_contact(assigned_at="2026-01-15T12:00:00+00:00")
        assert contact.assigned_at == _NOW


class TestContactFrozen:
    def test_cannot_modify_field(self) -> None:
        """Frozen model rejects field assignment."""
        contact = _make_contact()
        with pytest.raises(ValidationError):
            contact.phone = "+70000000000"

    def test_cannot_modify_optional_field(self) -> None:
        """Frozen model rejects optional field assignment too."""
        contact = _make_contact(name="Test")
        with pytest.raises(ValidationError):
            contact.name = "Changed"


class TestContactValidation:
    def test_missing_required_field_raises(self) -> None:
        """Missing phone raises ValidationError."""
        with pytest.raises(ValidationError):
            Contact.model_validate({"id": 1, "created_at": _NOW, "updated_at": _NOW})

    def test_wrong_type_raises(self) -> None:
        """Wrong type for id raises ValidationError."""
        with pytest.raises(ValidationError):
            _make_contact(id="not_an_int")

    def test_parses_iso_datetime_string(self) -> None:
        """Pydantic parses ISO datetime strings from Supabase responses."""
        contact = _make_contact(
            created_at="2026-01-15T12:00:00+00:00",
            updated_at="2026-01-15T12:00:00+00:00",
        )
        assert contact.created_at == _NOW
        assert contact.updated_at == _NOW


class TestContactRoundtrip:
    def test_model_dump_roundtrip(self) -> None:
        """Contact survives dict -> model -> dict roundtrip."""
        contact = _make_contact(name="Anna", age=28)
        data = contact.model_dump()
        restored = Contact.model_validate(data)
        assert restored == contact

    def test_model_dump_mode_json(self) -> None:
        """model_dump(mode='json') produces JSON-serializable dict."""
        contact = _make_contact()
        data = contact.model_dump(mode="json")
        assert isinstance(data["created_at"], str)
