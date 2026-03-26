"""Tests for Blacklist model."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.blacklist import Blacklist

_NOW = datetime(2026, 3, 25, 12, 0, 0)


def _make_blacklist(**overrides) -> Blacklist:
    defaults = {
        "id": UUID("eeeeeeee-1111-2222-3333-444444444444"),
        "girl_id": UUID("12345678-1234-1234-1234-123456789abc"),
        "reason": "Нарушение условий",
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Blacklist.model_validate(defaults)


class TestBlacklistCreation:
    def test_minimal_fields(self) -> None:
        bl = _make_blacklist()
        assert bl.reason == "Нарушение условий"

    def test_defaults(self) -> None:
        bl = _make_blacklist()
        assert bl.removed_at is None
        assert bl.remove_reason is None

    def test_removed(self) -> None:
        bl = _make_blacklist(
            removed_at=date(2026, 3, 20),
            remove_reason="Ошибка",
        )
        assert bl.removed_at == date(2026, 3, 20)


class TestBlacklistFrozen:
    def test_immutable(self) -> None:
        bl = _make_blacklist()
        with pytest.raises(ValidationError):
            bl.reason = "Другое"
