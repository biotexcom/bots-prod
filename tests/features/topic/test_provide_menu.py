"""Tests for provide_menu — sends/updates topic menu at startup."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.features.topic.provide_menu import provide_menu


@pytest.fixture
def bot() -> AsyncMock:
    b = AsyncMock()
    sent = MagicMock()
    sent.message_id = 1
    b.send_message.return_value = sent
    return b


class TestProvideMenu:
    @pytest.mark.asyncio
    async def test_sends_menu_message(self, bot: AsyncMock) -> None:
        settings = MagicMock()
        settings.call.topic_group_id = -100123
        settings.call.topic_thread_id = 42

        with patch(
            "call_bot.features.topic.provide_menu.get_settings",
            return_value=settings,
        ):
            await provide_menu(bot)

        bot.send_message.assert_called_once()
        call_kwargs = bot.send_message.call_args
        assert call_kwargs[1].get("message_thread_id") == 42 or (
            call_kwargs[0][0] == -100123
        )

    @pytest.mark.asyncio
    async def test_menu_has_inline_keyboard(self, bot: AsyncMock) -> None:
        settings = MagicMock()
        settings.call.topic_group_id = -100123
        settings.call.topic_thread_id = 42

        with patch(
            "call_bot.features.topic.provide_menu.get_settings",
            return_value=settings,
        ):
            await provide_menu(bot)

        call_kwargs = bot.send_message.call_args[1]
        assert "reply_markup" in call_kwargs
