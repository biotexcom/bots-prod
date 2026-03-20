"""Tests for TraineeCardService — collects card data from 3 sources."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.models.contact import Contact
from call_bot.services.trainee_card_service import TraineeCardService


def _make_contact(**overrides: object) -> Contact:
    now = datetime.now(UTC)
    defaults: dict[str, object] = {
        "id": 42,
        "phone": "+79001234567",
        "name": "Anna",
        "created_at": now,
        "updated_at": now,
    }
    defaults.update(overrides)
    return Contact.model_validate(defaults)


class TestGetCardData:
    @pytest.mark.asyncio
    async def test_returns_card_data_with_all_fields(self) -> None:
        session = AsyncMock()
        session.get_msg_id.return_value = 999
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState()
        reader = AsyncMock()
        contact = _make_contact()
        reader.get_by_id.return_value = contact

        service = TraineeCardService(session=session, call_state=call_state, reader=reader)
        result = await service.get_card_data(telegram_id=100, contact_id=42)

        assert isinstance(result, CardData)
        assert result.contact is contact
        assert result.call_state == ContactState()
        assert result.msg_id == 999

    @pytest.mark.asyncio
    async def test_delegates_to_correct_sources(self) -> None:
        session = AsyncMock()
        session.get_msg_id.return_value = 777
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState()
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(id=55)

        service = TraineeCardService(session=session, call_state=call_state, reader=reader)
        await service.get_card_data(telegram_id=200, contact_id=55)

        session.get_msg_id.assert_awaited_once_with(200)
        call_state.get_state.assert_awaited_once_with(200, 55)
        reader.get_by_id.assert_awaited_once_with(55)

    @pytest.mark.asyncio
    async def test_msg_id_none_when_not_saved(self) -> None:
        session = AsyncMock()
        session.get_msg_id.return_value = None
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState()
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()

        service = TraineeCardService(session=session, call_state=call_state, reader=reader)
        result = await service.get_card_data(telegram_id=100, contact_id=42)

        assert result.msg_id is None
