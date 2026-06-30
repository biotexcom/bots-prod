"""Tests for ContactTrash model."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from apps.call_bot.models.contact_trash import ContactTrash
from apps.call_bot.models.enums import TrashReason


def test_contact_trash_minimal() -> None:
    ct = ContactTrash(
        id=1,
        trash_reason="rejected",
        trashed_at=datetime.now(tz=UTC),
    )
    assert ct.trash_reason == TrashReason.REJECTED
    assert ct.name is None


def test_contact_trash_is_frozen() -> None:
    ct = ContactTrash(
        id=1,
        trash_reason="rejected",
        trashed_at=datetime.now(tz=UTC),
    )
    with pytest.raises(ValidationError):
        ct.name = "other"  # type: ignore[misc]


def test_contact_trash_validates_trash_reason() -> None:
    with pytest.raises(ValidationError):
        ContactTrash(
            id=1,
            trash_reason="invalid_reason",
            trashed_at=datetime.now(tz=UTC),
        )
