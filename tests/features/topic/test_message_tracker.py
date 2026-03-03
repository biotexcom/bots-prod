"""Tests for FSMMessageTracker — FSM-based message ID tracking."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramAPIError

from call_bot.features.topic.services.message_tracker import FSMMessageTracker


@pytest.fixture
def state() -> AsyncMock:
    """FSMContext mock with get_data/update_data."""
    s = AsyncMock()
    s.get_data.return_value = {}
    return s


@pytest.fixture
def tracker(state: AsyncMock) -> FSMMessageTracker:
    return FSMMessageTracker(state)


class TestTrack:
    @pytest.mark.asyncio
    async def test_track_adds_message_id(
        self, tracker: FSMMessageTracker, state: AsyncMock
    ) -> None:
        await tracker.track(101)
        state.update_data.assert_called_once()
        call_arg = state.update_data.call_args[0][0]
        assert 101 in call_arg["tracked_msg_ids"]

    @pytest.mark.asyncio
    async def test_track_appends_to_existing(
        self, tracker: FSMMessageTracker, state: AsyncMock
    ) -> None:
        state.get_data.return_value = {"tracked_msg_ids": [100]}
        await tracker.track(101)
        call_arg = state.update_data.call_args[0][0]
        assert call_arg["tracked_msg_ids"] == [100, 101]


class TestSendAndTrack:
    @pytest.mark.asyncio
    async def test_sends_message_and_tracks_id(
        self, tracker: FSMMessageTracker, state: AsyncMock
    ) -> None:
        bot = AsyncMock()
        sent_msg = MagicMock()
        sent_msg.message_id = 42
        bot.send_message.return_value = sent_msg

        result = await tracker.send_and_track(
            bot, chat_id=123, text="hello", message_thread_id=456
        )

        assert result == 42
        bot.send_message.assert_called_once_with(123, "hello", message_thread_id=456)
        call_arg = state.update_data.call_args[0][0]
        assert 42 in call_arg["tracked_msg_ids"]


class TestClearAll:
    @pytest.mark.asyncio
    async def test_deletes_tracked_messages(
        self, tracker: FSMMessageTracker, state: AsyncMock
    ) -> None:
        state.get_data.return_value = {"tracked_msg_ids": [10, 20, 30]}
        bot = AsyncMock()

        count = await tracker.clear_all(bot, chat_id=123)

        assert count == 3
        bot.delete_messages.assert_called_once_with(123, [10, 20, 30])

    @pytest.mark.asyncio
    async def test_returns_zero_when_no_messages(
        self, tracker: FSMMessageTracker, state: AsyncMock
    ) -> None:
        count = await tracker.clear_all(AsyncMock(), chat_id=123)
        assert count == 0

    @pytest.mark.asyncio
    async def test_clears_state_after_delete(
        self, tracker: FSMMessageTracker, state: AsyncMock
    ) -> None:
        state.get_data.return_value = {"tracked_msg_ids": [10]}
        bot = AsyncMock()

        await tracker.clear_all(bot, chat_id=123)

        call_arg = state.update_data.call_args[0][0]
        assert call_arg["tracked_msg_ids"] == []

    @pytest.mark.asyncio
    async def test_handles_delete_error_gracefully(
        self, tracker: FSMMessageTracker, state: AsyncMock
    ) -> None:
        state.get_data.return_value = {"tracked_msg_ids": [10, 20]}
        bot = AsyncMock()
        bot.delete_messages.side_effect = TelegramAPIError(
            method="deleteMessages", message="Telegram API error"
        )

        count = await tracker.clear_all(bot, chat_id=123)

        assert count == 2
        # State still cleared even on error
        call_arg = state.update_data.call_args[0][0]
        assert call_arg["tracked_msg_ids"] == []
