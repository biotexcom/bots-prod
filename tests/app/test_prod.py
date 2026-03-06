"""Tests for call_bot.app.prod — startup/shutdown lifecycle."""

from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramRetryAfter

from call_bot.app.prod import _setup_bot_info, on_shutdown, on_startup


class TestSetupBotInfo:
    @pytest.mark.asyncio
    async def test_sets_bot_name(self) -> None:
        bot = AsyncMock()
        await _setup_bot_info(bot)
        bot.set_my_name.assert_called_once()
        assert bot.set_my_name.call_args[0][0] == "Call Bot"

    @pytest.mark.asyncio
    async def test_sets_description(self) -> None:
        bot = AsyncMock()
        await _setup_bot_info(bot)
        bot.set_my_description.assert_called_once()

    @pytest.mark.asyncio
    async def test_sets_short_description(self) -> None:
        bot = AsyncMock()
        await _setup_bot_info(bot)
        bot.set_my_short_description.assert_called_once()

    @pytest.mark.asyncio
    async def test_deletes_commands(self) -> None:
        bot = AsyncMock()
        await _setup_bot_info(bot)
        bot.delete_my_commands.assert_called_once()

    @pytest.mark.asyncio
    async def test_suppresses_rate_limit(self) -> None:
        bot = AsyncMock()
        bot.set_my_name.side_effect = TelegramRetryAfter(
            method=AsyncMock(), message="Flood control", retry_after=30
        )
        await _setup_bot_info(bot)  # should not raise


class TestOnStartup:
    @pytest.mark.asyncio
    async def test_returns_menu_msg_id(self) -> None:
        bot = AsyncMock()
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(
                "call_bot.app.prod.provide_menu",
                AsyncMock(return_value=42),
            )
            result = await on_startup(bot)
        assert result == 42

    @pytest.mark.asyncio
    async def test_returns_none_when_no_menu(self) -> None:
        bot = AsyncMock()
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(
                "call_bot.app.prod.provide_menu",
                AsyncMock(return_value=None),
            )
            result = await on_startup(bot)
        assert result is None


class TestOnShutdown:
    @pytest.mark.asyncio
    async def test_closes_container_and_storage(self) -> None:
        container = AsyncMock()
        storage = AsyncMock()
        await on_shutdown(container, storage)
        container.close.assert_awaited_once()
        storage.close.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_closes_container_before_storage(self) -> None:
        call_order: list[str] = []
        container = AsyncMock()
        storage = AsyncMock()
        container.close.side_effect = lambda: call_order.append("container")
        storage.close.side_effect = lambda: call_order.append("storage")
        await on_shutdown(container, storage)
        assert call_order == ["container", "storage"]
