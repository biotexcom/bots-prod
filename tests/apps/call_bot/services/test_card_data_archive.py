"""get_card_data fetches archive history concurrently and puts it on CardData."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import asyncpg

from apps.call_bot.models.archive_history import ArchiveHistory
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.contact import Contact
from apps.call_bot.services.trainee_card_service import TraineeCardService


def _contact() -> Contact:
    now = datetime(2026, 5, 30, tzinfo=UTC)
    return Contact.model_validate({"id": 1, "created_at": now, "updated_at": now})


async def test_archive_attached_to_card_data() -> None:
    session = AsyncMock()
    session.get_main_msg_id.return_value = 5
    call_state = AsyncMock()
    call_state.get_state.return_value = ContactState()
    reader = AsyncMock()
    reader.get_by_id.return_value = _contact()
    phone_reader = AsyncMock()
    phone_reader.get_by_contact_id.return_value = []
    archive_reader = AsyncMock()
    archive = ArchiveHistory(
        reason="rejected", archived_at=datetime(2026, 5, 28, tzinfo=UTC), count=2
    )
    archive_reader.get_archive_history_by_contact.return_value = archive

    service = TraineeCardService(
        session, call_state, reader, phone_reader, archive_reader
    )
    data = await service.get_card_data(telegram_id=1, contact_id=1)

    assert data.archive == archive
    archive_reader.get_archive_history_by_contact.assert_awaited_once_with(1)


async def test_card_survives_archive_lookup_error() -> None:
    """An infra error in the trash lookup degrades the block to None, not the card.

    The archive block is decorative; an asyncpg failure there must not abort the
    card TaskGroup and blank the whole card.
    """
    session = AsyncMock()
    session.get_main_msg_id.return_value = 5
    call_state = AsyncMock()
    call_state.get_state.return_value = ContactState()
    reader = AsyncMock()
    reader.get_by_id.return_value = _contact()
    phone_reader = AsyncMock()
    phone_reader.get_by_contact_id.return_value = []
    archive_reader = AsyncMock()
    archive_reader.get_archive_history_by_contact.side_effect = asyncpg.PostgresError(
        "boom"
    )

    service = TraineeCardService(
        session, call_state, reader, phone_reader, archive_reader
    )
    data = await service.get_card_data(telegram_id=1, contact_id=1)

    assert data.archive is None
    assert data.contact is not None  # essential fetches still completed
