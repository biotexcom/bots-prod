"""Tests for schedule_delete utility."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.common.schedule_delete import schedule_delete


class TestScheduleDelete:
    @pytest.mark.asyncio
    async def test_schedules_deletion(self) -> None:
        """Messages are deleted after delay."""
        bot = MagicMock()
        bot.delete_messages = AsyncMock()

        schedule_delete(bot, chat_id=123, message_ids=[1, 2], delay=0.01)
        await asyncio.sleep(0.05)

        bot.delete_messages.assert_called_once_with(123, [1, 2])

    @pytest.mark.asyncio
    async def test_suppresses_deletion_errors(self) -> None:
        """Errors during deletion are logged, not raised."""
        bot = MagicMock()
        bot.delete_messages = AsyncMock(side_effect=Exception("API error"))

        schedule_delete(bot, chat_id=123, message_ids=[1], delay=0.01)
        await asyncio.sleep(0.05)
        # No exception raised — test passes

    @pytest.mark.asyncio
    async def test_empty_message_ids(self) -> None:
        """Empty list — no API call."""
        bot = MagicMock()
        bot.delete_messages = AsyncMock()

        schedule_delete(bot, chat_id=123, message_ids=[], delay=0.01)
        await asyncio.sleep(0.05)

        bot.delete_messages.assert_not_called()
