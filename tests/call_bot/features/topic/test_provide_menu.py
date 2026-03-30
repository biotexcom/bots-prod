"""Tests for provide_menu — sends topic menu at startup."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.features.topic.menu import build_menu_keyboard
from call_bot.features.topic.templates import MenuTemplates
from libs.common.provide_menu import provide_menu


@pytest.fixture
def bot() -> AsyncMock:
    b = AsyncMock()
    sent = MagicMock()
    sent.message_id = 1
    b.send_message.return_value = sent
    return b


class TestProvideMenu:
    async def test_sends_menu_message(self, bot: AsyncMock) -> None:
        await provide_menu(
            bot,
            group_id=-100123,
            thread_id=42,
            header=MenuTemplates.menu_header(),
            keyboard=build_menu_keyboard(),
            log_prefix="call",
        )

        bot.send_message.assert_called_once()
        call_kwargs = bot.send_message.call_args[1]
        assert call_kwargs.get("message_thread_id") == 42
        assert call_kwargs.get("chat_id") == -100123

    async def test_menu_has_inline_keyboard(self, bot: AsyncMock) -> None:
        await provide_menu(
            bot,
            group_id=-100123,
            thread_id=42,
            header=MenuTemplates.menu_header(),
            keyboard=build_menu_keyboard(),
            log_prefix="call",
        )

        call_kwargs = bot.send_message.call_args[1]
        assert "reply_markup" in call_kwargs

    async def test_returns_none_when_not_configured(self, bot: AsyncMock) -> None:
        result = await provide_menu(
            bot,
            group_id=None,
            thread_id=None,
            header=MenuTemplates.menu_header(),
            keyboard=build_menu_keyboard(),
            log_prefix="call",
        )

        assert result is None
        bot.send_message.assert_not_called()
