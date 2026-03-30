"""Tests for ContactTrash model."""

from datetime import datetime, timezone

import pytest

from call_bot.models.contact_trash import ContactTrash
from call_bot.models.enums import TrashReason


def test_contact_trash_minimal() -> None:
    ct = ContactTrash(
        id=1,
        phone="+998901234567",
        trash_reason="rejected",
        trashed_at=datetime.now(tz=timezone.utc),
    )
    assert ct.phone == "+998901234567"
    assert ct.trash_reason == TrashReason.REJECTED


def test_contact_trash_is_frozen() -> None:
    ct = ContactTrash(
        id=1,
        phone="+998901234567",
        trash_reason="rejected",
        trashed_at=datetime.now(tz=timezone.utc),
    )
    with pytest.raises(Exception):
        ct.phone = "other"  # type: ignore[misc]


def test_contact_trash_validates_trash_reason() -> None:
    with pytest.raises(Exception):
        ContactTrash(
            id=1,
            phone="+998901234567",
            trash_reason="invalid_reason",
            trashed_at=datetime.now(tz=timezone.utc),
        )
