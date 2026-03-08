"""Tests for poller monitor topic handler."""

import asyncio
from collections.abc import Generator

import pytest
from aiogram import Dispatcher, Router
from aiogram.fsm.storage.memory import MemoryStorage

from call_bot.common.active_pollers import (
    get_active_pollers,
    register_poller,
)
from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.handlers.monitor import create_router
from tests.mock_server import MockTelegramBot

CHAT_ID = -1001234567890
THREAD_ID = 42
USER_ID = 999


@pytest.fixture(autouse=True)
def _clean_registry() -> Generator[None]:
    get_active_pollers().clear()
    yield
    for info in get_active_pollers().values():
        info.task.cancel()
    get_active_pollers().clear()


@pytest.fixture
def dp() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    router = Router(name="test_topic")
    router.include_router(create_router())
    dp.include_router(router)
    return dp


class TestOnPollers:
    @pytest.mark.asyncio
    async def test_no_pollers_shows_alert(self, dp: Dispatcher) -> None:
        async with MockTelegramBot(
            dp,
            chat_id=CHAT_ID,
            chat_type="supergroup",
            message_thread_id=THREAD_ID,
            user_id=USER_ID,
        ) as bot:
            await bot.click_button(
                TopicMenuCallback(action="pollers").pack(),
                message_id=1,
            )
            # callback.answer with show_alert — no message sent to chat

    @pytest.mark.asyncio
    async def test_with_pollers_sends_message(self, dp: Dispatcher) -> None:
        task = asyncio.create_task(asyncio.sleep(3600))
        register_poller(
            contact_id=42,
            task=task,
            phone="+998901234567",
            telegram_id=111,
            started_at=0,
        )
        async with MockTelegramBot(
            dp,
            chat_id=CHAT_ID,
            chat_type="supergroup",
            message_thread_id=THREAD_ID,
            user_id=USER_ID,
        ) as bot:
            await bot.click_button(
                TopicMenuCallback(action="pollers").pack(),
                message_id=1,
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "contact=42" in last.text
            assert "tg=111" in last.text
        task.cancel()
