"""Tests for PostBirthRecord and PostBirthPhone models."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.post_birth import PostBirthPhone, PostBirthRecord

_NOW = datetime(2026, 3, 25, 12, 0, 0)


def _make_post_birth(**overrides) -> PostBirthRecord:
    defaults = {
        "id": UUID("ffffffff-1111-2222-3333-444444444444"),
        "girl_id": UUID("12345678-1234-1234-1234-123456789abc"),
        "program_id": UUID("dddddddd-1111-2222-3333-444444444444"),
        "birth_date": date(2026, 8, 15),
        "cesarean": False,
        "can_return": True,
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return PostBirthRecord.model_validate(defaults)


class TestPostBirthRecord:
    def test_minimal_fields(self) -> None:
        pb = _make_post_birth()
        assert pb.birth_date == date(2026, 8, 15)
        assert pb.cesarean is False
        assert pb.can_return is True

    def test_defaults(self) -> None:
        pb = _make_post_birth()
        assert pb.available_from is None
        assert pb.no_return_reason is None

    def test_cannot_return(self) -> None:
        pb = _make_post_birth(
            can_return=False,
            no_return_reason="Здоровье",
        )
        assert pb.can_return is False
        assert pb.no_return_reason == "Здоровье"


class TestPostBirthPhone:
    def test_creation(self) -> None:
        phone = PostBirthPhone.model_validate(
            {
                "id": UUID("11111111-2222-3333-4444-555555555555"),
                "post_birth_id": UUID("ffffffff-1111-2222-3333-444444444444"),
                "phone": "+380501234567",
                "created_at": _NOW,
            }
        )
        assert phone.phone == "+380501234567"

    def test_frozen(self) -> None:
        phone = PostBirthPhone.model_validate(
            {
                "id": UUID("11111111-2222-3333-4444-555555555555"),
                "post_birth_id": UUID("ffffffff-1111-2222-3333-444444444444"),
                "phone": "+380501234567",
                "created_at": _NOW,
            }
        )
        with pytest.raises(ValidationError):
            phone.phone = "other"
