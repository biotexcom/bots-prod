"""Tests for /start handler — resets session and sends onboarding."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.features.trainee import setup as setup_manager
from call_bot.models.contact import Contact
from call_bot.repositories.protocols import ContactByIdReader
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.batch_service import BatchService
from call_bot.services.protocols import BatchFetcher
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerAuthChecker, ManagerRoleReader
from tests.mock_server import MockTelegramBot

DEFAULT_USER_ID = 123456789
_MOCK_BOT_ID = 1234567890


def _make_manager() -> Manager:
    return Manager(
        id=1,
        telegram_id=DEFAULT_USER_ID,
        name="Test Manager",
        real_name=None,
        role=ManagerRole.TRAINEE,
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
        self.session = AsyncMock(spec=RedisTraineeSession)
        self.call_state = AsyncMock(spec=RedisCallState)
        self.manager_auth.get_by_telegram_id.return_value = _make_manager()
        self.manager_role.get_active_by_role.return_value = [_make_manager()]
        self.batch_service.calc_start_position.return_value = 0
        # Defaults: no active call, no batch, no msg_id
        self.call_state.has_active_call.return_value = False
        self.session.get_batch.return_value = None
        self.session.get_msg_id.return_value = None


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
    def session(self) -> RedisTraineeSession:
        return self._holder.session

    @provide
    def call_state(self) -> RedisCallState:
        return self._holder.call_state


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
def storage() -> MemoryStorage:
    return MemoryStorage()


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder, storage: MemoryStorage) -> AsyncIterator[Dispatcher]:
    """Create dispatcher with trainee feature and test DI."""
    dp = Dispatcher(storage=storage)
    dp.include_router(setup_manager())
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


class TestStartHandler:
    @pytest.mark.asyncio
    async def test_start_shows_onboarding(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            # Two messages sent: instruction + ready prompt with "Understood" button
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Last message is the ready prompt with "Understood" button
            bot.assert_last_bot_message_has_button("Понятно")

    @pytest.mark.asyncio
    async def test_start_resets_session_and_call_state(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start calls session.reset() and call_state.reset()."""
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

        holder.session.reset.assert_awaited_once_with(DEFAULT_USER_ID)
        holder.call_state.reset.assert_awaited_once_with(DEFAULT_USER_ID)


class TestStartCallProtection:
    """Active call blocks /start via RedisCallState.has_active_call()."""

    @pytest.mark.asyncio
    async def test_start_blocked_during_active_call(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start with active call -> 'wait for result' reply."""
        holder.call_state.has_active_call.return_value = True

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Дождитесь результата звонка" in last.text

            # session.reset NOT called — dialog not started
            holder.session.reset.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_start_without_active_call_shows_onboarding(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start without active call -> onboarding."""
        holder.call_state.has_active_call.return_value = False

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            bot.assert_last_bot_message_has_button("Понятно")
