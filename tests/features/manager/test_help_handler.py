"""Tests for /help handler in manager feature."""

from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from aiogram import Dispatcher, Router
from aiogram.fsm.storage.memory import MemoryStorage

from call_bot.features.manager.handlers.help import create_help_router
from tests.mock_server.client import MockTelegramBot

_MANAGER_TG_ID = 111222333


@pytest_asyncio.fixture
async def dp() -> AsyncIterator[Dispatcher]:
    dp_obj = Dispatcher(storage=MemoryStorage())
    router = Router(name="test_manager")
    router.include_router(create_help_router())
    dp_obj.include_router(router)
    yield dp_obj


class TestHelpHandler:
    @pytest.mark.asyncio
    async def test_help_returns_instruction(self, dp: Dispatcher) -> None:
        async with MockTelegramBot(dp, user_id=_MANAGER_TG_ID) as bot:
            await bot.send_message("/help")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "/start" in last.text
