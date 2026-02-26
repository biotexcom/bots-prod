"""Tests for /start handler -- launches manager dialog."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram_dialog import setup_dialogs
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.dialogs.manager import manager_dialog
from call_bot.handlers.manager.start import manager_router
from call_bot.models.contact import Contact
from call_bot.services.batch_service import BatchService
from call_bot.services.call_result_service import CallResultService
from call_bot.services.protocols import ContactReader
from tests.mock_server import MockTelegramBot


class MockHolder:
    """Holds all mock dependencies for handler tests."""

    def __init__(self) -> None:
        self.batch_service = AsyncMock(spec=BatchService)
        self.call_result_service = AsyncMock(spec=CallResultService)
        self.contact_reader = AsyncMock(spec=ContactReader)


class _MockProvider(Provider):
    """Test DI provider that returns mocks from MockHolder."""

    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def batch_service(self) -> BatchService:
        return self._holder.batch_service

    @provide
    def call_result_service(self) -> CallResultService:
        return self._holder.call_result_service

    @provide
    def contact_reader(self) -> ContactReader:
        return self._holder.contact_reader


def _make_contact(contact_id: int, phone: str, name: str) -> Contact:
    now = datetime.now(UTC)
    return Contact(
        id=contact_id,
        phone=phone,
        name=name,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    """Create dispatcher with dialog, router, and test DI."""
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(manager_dialog)
    dp.include_router(manager_router)
    setup_dialogs(dp)
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    # Detach routers so they can be reattached in next test
    manager_dialog._parent_router = None
    manager_router._parent_router = None
    await container.close()


class TestStartHandler:
    @pytest.mark.asyncio
    async def test_start_sends_batch_list(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
            _make_contact(2, "+79002222222", "Maria"),
        ]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    @pytest.mark.asyncio
    async def test_start_shows_empty_when_no_contacts(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        from call_bot.errors import BatchExhaustedError

        holder.batch_service.get_batch.side_effect = BatchExhaustedError()

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Нет контактов" in last.text
