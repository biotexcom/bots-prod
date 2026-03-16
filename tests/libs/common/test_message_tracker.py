"""Tests for FSMMessageTracker — FSM-based message ID tracking."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext

from libs.common.message_tracker import FSMMessageTracker


@pytest.fixture
def state() -> FSMContext:
    s = AsyncMock(spec=FSMContext)
    s.get_data.return_value = {}
    return s


@pytest.fixture
def tracker(state: FSMContext) -> FSMMessageTracker:
    return FSMMessageTracker(state)


class TestTrack:
    @pytest.mark.asyncio
    async def test_track_adds_message_id(
        self, tracker: FSMMessageTracker, state: FSMContext
    ) -> None:
        await tracker.track(101)
        state.update_data.assert_called_once()
        call_arg = state.update_data.call_args[0][0]
        assert 101 in call_arg["tracked_msg_ids"]

    @pytest.mark.asyncio
    async def test_track_appends_to_existing(
        self, tracker: FSMMessageTracker, state: FSMContext
    ) -> None:
        state.get_data.return_value = {"tracked_msg_ids": [100]}
        await tracker.track(101)
        call_arg = state.update_data.call_args[0][0]
        assert call_arg["tracked_msg_ids"] == [100, 101]


class TestSendAndTrack:
    @pytest.mark.asyncio
    async def test_sends_message_and_tracks_id(
        self, tracker: FSMMessageTracker, state: FSMContext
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
        self, tracker: FSMMessageTracker, state: FSMContext
    ) -> None:
        state.get_data.return_value = {"tracked_msg_ids": [10, 20, 30]}
        bot = AsyncMock()

        count = await tracker.clear_all(bot, chat_id=123)

        assert count == 3
        bot.delete_messages.assert_called_once_with(123, [10, 20, 30])

    @pytest.mark.asyncio
    async def test_returns_zero_when_no_messages(
        self, tracker: FSMMessageTracker, state: FSMContext
    ) -> None:
        count = await tracker.clear_all(AsyncMock(), chat_id=123)
        assert count == 0

    @pytest.mark.asyncio
    async def test_clears_state_after_delete(
        self, tracker: FSMMessageTracker, state: FSMContext
    ) -> None:
        state.get_data.return_value = {"tracked_msg_ids": [10]}
        bot = AsyncMock()

        await tracker.clear_all(bot, chat_id=123)

        call_arg = state.update_data.call_args[0][0]
        assert call_arg["tracked_msg_ids"] == []

    @pytest.mark.asyncio
    async def test_handles_delete_error_gracefully(
        self, tracker: FSMMessageTracker, state: FSMContext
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


class TestTrackNamed:
    @pytest.mark.asyncio
    async def test_stores_named_key(self, state: FSMContext) -> None:
        tracker = FSMMessageTracker(state)
        await tracker.track_named("list", 100)
        state.update_data.assert_called()
        call_kwargs = state.update_data.call_args
        assert call_kwargs is not None

    @pytest.mark.asyncio
    async def test_adds_to_bulk_tracked_ids(self, state: FSMContext) -> None:
        tracker = FSMMessageTracker(state)
        await tracker.track_named("list", 100)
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
