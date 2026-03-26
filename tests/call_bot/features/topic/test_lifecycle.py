"""Tests for topic feature startup/shutdown lifecycle."""

from unittest.mock import AsyncMock, MagicMock, patch

from aiogram import Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.memory import MemoryStorage

_PROVIDE_MENU = "call_bot.features.topic.provide_menu"


class TestTopicStartup:
    async def test_calls_provide_menu(self) -> None:
        with patch(_PROVIDE_MENU, new_callable=AsyncMock, return_value=42) as mock_menu:
            from call_bot.features.topic import setup

            router = setup()
            dp = Dispatcher(storage=MemoryStorage())
            dp.include_router(router)
            await dp.emit_startup(bot=AsyncMock())
            mock_menu.assert_awaited_once()


class TestTopicShutdown:
    async def test_deletes_menu_message_with_correct_args(self) -> None:
        from libs.config import get_settings

        settings = get_settings()
        with patch(_PROVIDE_MENU, new_callable=AsyncMock, return_value=42):
            from call_bot.features.topic import setup

            router = setup()
            dp = Dispatcher(storage=MemoryStorage())
            dp.include_router(router)
            bot = AsyncMock()
            await dp.emit_startup(bot=bot)
            await dp.emit_shutdown(bot=bot)
            bot.delete_message.assert_awaited_once_with(
                settings.call.topic_group_id,
                42,
            )

    async def test_shutdown_suppresses_telegram_error(self) -> None:
        with patch(_PROVIDE_MENU, new_callable=AsyncMock, return_value=42):
            from call_bot.features.topic import setup

            router = setup()
            dp = Dispatcher(storage=MemoryStorage())
            dp.include_router(router)
            bot = AsyncMock()
            bot.delete_message.side_effect = TelegramAPIError(
                method=MagicMock(),
                message="msg not found",
            )
            await dp.emit_startup(bot=bot)
            await dp.emit_shutdown(bot=bot)  # should not raise

    async def test_shutdown_skips_when_no_menu(self) -> None:
        with patch(_PROVIDE_MENU, new_callable=AsyncMock, return_value=None):
            from call_bot.features.topic import setup

            router = setup()
            dp = Dispatcher(storage=MemoryStorage())
            dp.include_router(router)
            bot = AsyncMock()
            await dp.emit_startup(bot=bot)
            await dp.emit_shutdown(bot=bot)
            bot.delete_message.assert_not_awaited()
