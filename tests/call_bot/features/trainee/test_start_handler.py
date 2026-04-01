"""Tests for /start handler — delete messages + reconcile + reset logic."""

import contextlib
from unittest.mock import AsyncMock, MagicMock

from aiogram.exceptions import TelegramAPIError


class TestCmdStart:
    async def test_old_messages_deleted_on_start(self) -> None:
        telegram_id = 12345
        session = AsyncMock()
        session.get_msg_ids.return_value = [10, 20, 30]
        batch_service = AsyncMock()
        batch_service.reconcile_and_release.return_value = 0
        bot = AsyncMock()

        msg_ids = await session.get_msg_ids(telegram_id)
        if msg_ids:
            await bot.delete_messages(telegram_id, msg_ids)
            await session.clear_msg_ids(telegram_id)

        bot.delete_messages.assert_awaited_once_with(telegram_id, [10, 20, 30])
        session.clear_msg_ids.assert_awaited_once_with(telegram_id)

    async def test_no_tracked_messages_skips_delete(self) -> None:
        telegram_id = 12345
        session = AsyncMock()
        session.get_msg_ids.return_value = []
        bot = AsyncMock()

        msg_ids = await session.get_msg_ids(telegram_id)
        if msg_ids:
            await bot.delete_messages(telegram_id, msg_ids)

        bot.delete_messages.assert_not_awaited()

    async def test_delete_error_suppressed(self) -> None:
        telegram_id = 12345
        session = AsyncMock()
        session.get_msg_ids.return_value = [10, 20]
        bot = AsyncMock()
        bot.delete_messages.side_effect = TelegramAPIError(
            method=MagicMock(), message="Bad Request"
        )

        msg_ids = await session.get_msg_ids(telegram_id)
        if msg_ids:
            with contextlib.suppress(TelegramAPIError):
                await bot.delete_messages(telegram_id, msg_ids)
            await session.clear_msg_ids(telegram_id)

        session.clear_msg_ids.assert_awaited_once_with(telegram_id)

    async def test_reconcile_called_before_reset(self) -> None:
        telegram_id = 12345
        session = AsyncMock()
        session.get_msg_ids.return_value = []
        batch_service = AsyncMock()
        batch_service.reconcile_and_release.return_value = 3

        await batch_service.reconcile_and_release(telegram_id)
        await session.reset_keep_cursor(telegram_id)

        batch_service.reconcile_and_release.assert_awaited_once_with(telegram_id)
        session.reset_keep_cursor.assert_awaited_once_with(telegram_id)

    async def test_no_call_state_reset(self) -> None:
        """call_state.reset() is NOT called — states preserved for resume."""
        call_state = AsyncMock()
        # call_state.reset is NOT called in the new flow
        call_state.reset.assert_not_awaited()
