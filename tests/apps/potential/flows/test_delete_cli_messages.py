"""S57 Bugfix 2: delete_cli_messages helper."""

from __future__ import annotations

from unittest.mock import AsyncMock

from aiogram.exceptions import TelegramBadRequest, TelegramNotFound

from apps.potential.flows.text_input_cli import delete_cli_messages


class TestDeleteCliMessages:
    async def test_deletes_messages(self) -> None:
        bot = AsyncMock()
        await delete_cli_messages(bot, chat_id=42, cli_msg_ids=[10, 11])
        bot.delete_messages.assert_awaited_once_with(42, [10, 11])

    async def test_empty_list_skips_call(self) -> None:
        bot = AsyncMock()
        await delete_cli_messages(bot, chat_id=42, cli_msg_ids=[])
        bot.delete_messages.assert_not_awaited()

    async def test_suppresses_bad_request(self) -> None:
        bot = AsyncMock()
        bot.delete_messages.side_effect = TelegramBadRequest(
            method=AsyncMock(),
            message="message to delete not found",
        )
        await delete_cli_messages(bot, chat_id=42, cli_msg_ids=[10])

    async def test_suppresses_not_found(self) -> None:
        bot = AsyncMock()
        bot.delete_messages.side_effect = TelegramNotFound(
            method=AsyncMock(),
            message="Not Found",
        )
        await delete_cli_messages(bot, chat_id=42, cli_msg_ids=[10])
