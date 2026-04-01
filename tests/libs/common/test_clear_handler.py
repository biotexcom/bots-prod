"""Tests for shared create_clear_router."""

from collections.abc import AsyncIterator

import pytest_asyncio
from aiogram import Dispatcher, Router
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.storage.memory import MemoryStorage

from libs.common.clear_handler import create_clear_router
from tests.mock_server import MockTelegramBot


class _TestCallback(CallbackData, prefix="test_menu"):
    action: str


@pytest_asyncio.fixture
async def dp() -> AsyncIterator[Dispatcher]:
    dp = Dispatcher(storage=MemoryStorage())
    parent = Router(name="test_parent")
    parent.include_router(
        create_clear_router(
            name="test_clear",
            callback_cls=_TestCallback,
            action_value="clear",
            log_event="test_cleared",
        )
    )
    dp.include_router(parent)
    yield dp


class TestClearHandler:
    async def test_clear_answers_callback(self, dp: Dispatcher) -> None:
        async with MockTelegramBot(dp) as bot:
            cb_data = _TestCallback(action="clear").pack()
            await bot.click_button(cb_data, message_id=1)
            answers = bot.get_callback_answers()
            assert len(answers) >= 1

    async def test_clear_shows_alert(self, dp: Dispatcher) -> None:
        async with MockTelegramBot(dp) as bot:
            cb_data = _TestCallback(action="clear").pack()
            await bot.click_button(cb_data, message_id=1)
            answers = bot.get_callback_answers()
            # mock server encodes booleans as strings in form data
            assert answers[-1].data.get("show_alert") in (False, "false")
