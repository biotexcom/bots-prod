"""Tests for /start handler -- launches trainee dialog."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram_dialog import setup_dialogs
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.features.trainee import setup as setup_manager
from call_bot.models.contact import Contact
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.repositories.protocols import (
    ContactByIdReader,
    ManagerAuthChecker,
    ManagerRoleReader,
)
from call_bot.services.batch_service import BatchService
from call_bot.services.protocols import BatchFetcher, WebhookResultConsumer
from call_bot.services.webhook_result_store import WebhookResultStore
from tests.mock_server import MockTelegramBot

DEFAULT_USER_ID = 123456789


def _make_manager() -> Manager:
    return Manager(
        id=1,
        telegram_id=DEFAULT_USER_ID,
        name="Test Manager",
        real_name=None,
        role=ManagerRole.MANAGER,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class MockHolder:
    """Holds all mock dependencies for handler tests."""

    def __init__(self) -> None:
        self.batch_service = AsyncMock(spec=BatchService)
        self.contact_reader = AsyncMock(spec=ContactByIdReader)
        self.manager_auth = AsyncMock(spec=ManagerAuthChecker)
        self.manager_role = AsyncMock(spec=ManagerRoleReader)
        self.result_store = AsyncMock(spec=WebhookResultStore)
        self.manager_auth.get_by_telegram_id.return_value = _make_manager()
        self.manager_role.get_active_by_role.return_value = [_make_manager()]
        self.batch_service.calc_start_position.return_value = 0
        self.result_store.consume_results.return_value = {}


class _MockProvider(Provider):
    """Test DI provider that returns mocks from MockHolder."""

    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def batch_service(self) -> AnyOf[BatchService, BatchFetcher]:
        return self._holder.batch_service

    @provide
    def contact_reader(self) -> ContactByIdReader:
        return self._holder.contact_reader

    @provide
    def manager_auth(self) -> ManagerAuthChecker:
        return self._holder.manager_auth

    @provide
    def manager_role(self) -> ManagerRoleReader:
        return self._holder.manager_role

    @provide
    def result_store(self) -> AnyOf[WebhookResultStore, WebhookResultConsumer]:
        return self._holder.result_store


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
    """Create dispatcher with trainee feature and test DI."""
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(setup_manager())
    setup_dialogs(dp)
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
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
