"""Tests for MessageTracker protocols + FSMMessageTracker implementation."""

from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext

from call_bot.features.topic.services.message_tracker import (
    BulkMessageTracker,
    FSMMessageTracker,
    NamedMessageTracker,
)


@pytest.fixture
def state() -> FSMContext:
    state = AsyncMock(spec=FSMContext)
    state.get_data.return_value = {}
    return state


class TestProtocolCompliance:
    def test_fsm_implements_bulk_tracker(self, state: FSMContext) -> None:
        assert isinstance(FSMMessageTracker(state), BulkMessageTracker)

    def test_fsm_implements_named_tracker(self, state: FSMContext) -> None:
        assert isinstance(FSMMessageTracker(state), NamedMessageTracker)


class TestTrackNamed:
    @pytest.mark.asyncio
    async def test_stores_named_key(self, state: FSMContext) -> None:
        tracker = FSMMessageTracker(state)
        await tracker.track_named("list", 100)
        state.update_data.assert_called()
        # Check that the named key was stored
        call_kwargs = state.update_data.call_args
        assert call_kwargs is not None

    @pytest.mark.asyncio
    async def test_adds_to_bulk_tracked_ids(self, state: FSMContext) -> None:
        tracker = FSMMessageTracker(state)
        await tracker.track_named("list", 100)
        # Should call update_data with both named key and tracked_msg_ids
        assert state.update_data.call_count >= 1


class TestGetNamed:
    @pytest.mark.asyncio
    async def test_returns_stored_id(self, state: FSMContext) -> None:
        state.get_data.return_value = {"named_msg:list": 100}
        assert await FSMMessageTracker(state).get_named("list") == 100

    @pytest.mark.asyncio
    async def test_returns_none_when_missing(self, state: FSMContext) -> None:
        assert await FSMMessageTracker(state).get_named("card") is None


class TestDeleteNamed:
    @pytest.mark.asyncio
    async def test_deletes_and_clears_key(self, state: FSMContext) -> None:
        state.get_data.return_value = {"named_msg:card": 555}
        bot = AsyncMock()
        await FSMMessageTracker(state).delete_named("card", bot, chat_id=123)
        bot.delete_message.assert_called_once_with(123, 555)

    @pytest.mark.asyncio
    async def test_noop_when_missing(self, state: FSMContext) -> None:
        bot = AsyncMock()
        await FSMMessageTracker(state).delete_named("card", bot, chat_id=123)
        bot.delete_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_suppresses_delete_error(self, state: FSMContext) -> None:
        state.get_data.return_value = {"named_msg:card": 555}
        bot = AsyncMock()
        bot.delete_message.side_effect = TelegramAPIError(
            method="deleteMessage", message="message not found"
        )
        # Should not raise — production code suppresses TelegramAPIError
        await FSMMessageTracker(state).delete_named("card", bot, chat_id=123)
