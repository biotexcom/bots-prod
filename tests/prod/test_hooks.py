"""Tests for production lifecycle hooks."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.prod.hooks import BotInfoHook, MenuMessageHook


class TestBotInfoHook:
    @pytest.mark.asyncio
    async def test_calls_setup_bot_info(self) -> None:
        bot = AsyncMock()
        target = "call_bot.prod.hooks.setup_bot_info"
        with patch(target, new_callable=AsyncMock) as mock_setup:
            hook = BotInfoHook()
            await hook.on_startup(bot, MagicMock())
            mock_setup.assert_awaited_once_with(bot)


class TestMenuMessageHook:
    @pytest.mark.asyncio
    async def test_startup_stores_msg_id(self) -> None:
        bot = AsyncMock()
        target = "call_bot.prod.hooks.provide_menu"
        with patch(target, new_callable=AsyncMock, return_value=42):
            hook = MenuMessageHook()
            await hook.on_startup(bot, MagicMock())
            assert hook._msg_id == 42

    @pytest.mark.asyncio
    async def test_startup_stores_none_when_no_topic(self) -> None:
        bot = AsyncMock()
        target = "call_bot.prod.hooks.provide_menu"
        with patch(target, new_callable=AsyncMock, return_value=None):
            hook = MenuMessageHook()
            await hook.on_startup(bot, MagicMock())
            assert hook._msg_id is None

    @pytest.mark.asyncio
    async def test_shutdown_deletes_menu_message(self) -> None:
        bot = AsyncMock()
        settings = MagicMock()
        settings.call.topic_group_id = -100123
        hook = MenuMessageHook()
        hook._msg_id = 42
        await hook.on_shutdown(bot, settings)
        bot.delete_message.assert_awaited_once_with(-100123, 42)

    @pytest.mark.asyncio
    async def test_shutdown_skips_when_no_msg_id(self) -> None:
        bot = AsyncMock()
        settings = MagicMock()
        hook = MenuMessageHook()
        await hook.on_shutdown(bot, settings)
        bot.delete_message.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_shutdown_skips_when_no_owner_group(self) -> None:
        bot = AsyncMock()
        settings = MagicMock()
        settings.call.topic_group_id = None
        hook = MenuMessageHook()
        hook._msg_id = 42
        await hook.on_shutdown(bot, settings)
        bot.delete_message.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_shutdown_suppresses_telegram_error(self) -> None:
        from aiogram.exceptions import TelegramAPIError

        bot = AsyncMock()
        bot.delete_message.side_effect = TelegramAPIError(
            method=MagicMock(), message="msg not found"
        )
        settings = MagicMock()
        settings.call.topic_group_id = -100123
        hook = MenuMessageHook()
        hook._msg_id = 42
        await hook.on_shutdown(bot, settings)  # no error raised
