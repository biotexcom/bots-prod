"""Tests for shared provide_menu."""

from unittest.mock import AsyncMock, MagicMock

from aiogram import Dispatcher, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup

from libs.common.provide_menu import provide_menu, register_menu_hooks


class TestProvideMenu:
    async def test_sends_message_with_correct_params(self) -> None:
        mock_bot = AsyncMock()
        mock_bot.send_message.return_value = AsyncMock(message_id=42)
        keyboard = InlineKeyboardMarkup(inline_keyboard=[])
        result = await provide_menu(
            mock_bot,
            group_id=-100123,
            thread_id=7,
            header="Test header",
            keyboard=keyboard,
            log_prefix="test",
        )
        assert result == 42
        mock_bot.send_message.assert_called_once()
        kw = mock_bot.send_message.call_args.kwargs
        assert kw["chat_id"] == -100123
        assert kw["message_thread_id"] == 7
        assert kw["text"] == "Test header"

    async def test_returns_none_when_group_not_configured(self) -> None:
        mock_bot = AsyncMock()
        result = await provide_menu(
            mock_bot,
            group_id=None,
            thread_id=None,
            header="Test",
            keyboard=InlineKeyboardMarkup(inline_keyboard=[]),
            log_prefix="test",
        )
        assert result is None
        mock_bot.send_message.assert_not_called()


class TestRegisterMenuHooks:
    def test_registers_startup_and_shutdown(self) -> None:
        router = Router(name="test_menu")
        initial_startup = len(router.startup.handlers)
        initial_shutdown = len(router.shutdown.handlers)
        register_menu_hooks(
            router,
            group_id=-100123,
            thread_id=7,
            header="Test",
            keyboard=InlineKeyboardMarkup(inline_keyboard=[]),
            log_prefix="test",
        )
        assert len(router.startup.handlers) == initial_startup + 1
        assert len(router.shutdown.handlers) == initial_shutdown + 1

    async def test_startup_calls_provide_menu(self) -> None:
        router = Router(name="test_menu_start")
        keyboard = InlineKeyboardMarkup(inline_keyboard=[])
        register_menu_hooks(
            router,
            group_id=-100123,
            thread_id=7,
            header="Hello",
            keyboard=keyboard,
            log_prefix="test",
        )

        dp = Dispatcher(storage=MemoryStorage())
        dp.include_router(router)
        bot = AsyncMock()
        bot.send_message.return_value = AsyncMock(message_id=99)

        await dp.emit_startup(bot=bot)
        bot.send_message.assert_awaited_once()
        kw = bot.send_message.call_args.kwargs
        assert kw["chat_id"] == -100123
        assert kw["message_thread_id"] == 7
        assert kw["text"] == "Hello"

    async def test_shutdown_deletes_menu_message(self) -> None:
        router = Router(name="test_menu_del")
        register_menu_hooks(
            router,
            group_id=-100123,
            thread_id=7,
            header="Hello",
            keyboard=InlineKeyboardMarkup(inline_keyboard=[]),
            log_prefix="test",
        )

        dp = Dispatcher(storage=MemoryStorage())
        dp.include_router(router)
        bot = AsyncMock()
        bot.send_message.return_value = AsyncMock(message_id=99)

        await dp.emit_startup(bot=bot)
        await dp.emit_shutdown(bot=bot)
        bot.delete_message.assert_awaited_once_with(-100123, 99)

    async def test_shutdown_skips_when_no_menu(self) -> None:
        router = Router(name="test_menu_none")
        register_menu_hooks(
            router,
            group_id=None,
            thread_id=None,
            header="Hello",
            keyboard=InlineKeyboardMarkup(inline_keyboard=[]),
            log_prefix="test",
        )

        dp = Dispatcher(storage=MemoryStorage())
        dp.include_router(router)
        bot = AsyncMock()

        await dp.emit_startup(bot=bot)
        await dp.emit_shutdown(bot=bot)
        bot.delete_message.assert_not_awaited()

    async def test_shutdown_suppresses_telegram_error(self) -> None:
        router = Router(name="test_menu_err")
        register_menu_hooks(
            router,
            group_id=-100123,
            thread_id=7,
            header="Hello",
            keyboard=InlineKeyboardMarkup(inline_keyboard=[]),
            log_prefix="test",
        )

        dp = Dispatcher(storage=MemoryStorage())
        dp.include_router(router)
        bot = AsyncMock()
        bot.send_message.return_value = AsyncMock(message_id=99)
        bot.delete_message.side_effect = TelegramAPIError(
            method=MagicMock(),
            message="msg not found",
        )

        await dp.emit_startup(bot=bot)
        await dp.emit_shutdown(bot=bot)  # should not raise
