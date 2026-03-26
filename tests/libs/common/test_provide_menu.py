"""Tests for shared provide_menu."""

from unittest.mock import AsyncMock

from aiogram.types import InlineKeyboardMarkup

from libs.common.provide_menu import provide_menu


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
