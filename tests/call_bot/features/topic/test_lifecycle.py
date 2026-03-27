"""Tests for topic feature startup/shutdown lifecycle."""

from unittest.mock import AsyncMock, MagicMock, patch

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

_REGISTER_MENU_HOOKS = "call_bot.features.topic.register_menu_hooks"


class TestTopicStartup:
    async def test_calls_register_menu_hooks(self) -> None:
        with patch(_REGISTER_MENU_HOOKS) as mock_hooks:
            from call_bot.features.topic import setup

            setup()
            mock_hooks.assert_called_once()
            kwargs = mock_hooks.call_args.kwargs
            assert kwargs["log_prefix"] == "call"

    async def test_startup_calls_provide_menu(self) -> None:
        with patch(
            "libs.common.provide_menu.provide_menu",
            new_callable=AsyncMock,
            return_value=42,
        ):
            from call_bot.features.topic import setup

            router = setup()
            dp = Dispatcher(storage=MemoryStorage())
            dp.include_router(router)
            await dp.emit_startup(bot=AsyncMock())


class TestTopicShutdown:
    async def test_deletes_menu_message_with_correct_args(self) -> None:
        from libs.config import get_settings

        settings = get_settings()
        with patch(
            "libs.common.provide_menu.provide_menu",
            new_callable=AsyncMock,
            return_value=42,
        ):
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
        from aiogram.exceptions import TelegramAPIError

        with patch(
            "libs.common.provide_menu.provide_menu",
            new_callable=AsyncMock,
            return_value=42,
        ):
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
        with patch(
            "libs.common.provide_menu.provide_menu",
            new_callable=AsyncMock,
            return_value=None,
        ):
            from call_bot.features.topic import setup

            router = setup()
            dp = Dispatcher(storage=MemoryStorage())
            dp.include_router(router)
            bot = AsyncMock()
            await dp.emit_startup(bot=bot)
            await dp.emit_shutdown(bot=bot)
            bot.delete_message.assert_not_awaited()
