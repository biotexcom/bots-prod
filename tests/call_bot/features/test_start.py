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
from libs.telegram.protocols import CallTopicEnsurer, PotentialTopicEnsurer
from selection.repositories.protocols import ContactSelectionReader
from tests.mock_server import MockTelegramBot

DEFAULT_USER_ID = 123456789
_MOCK_BOT_ID = 1234567890


def _make_manager() -> Manager:
    return Manager(
        id=1,
        telegram_id=DEFAULT_USER_ID,
        pseudonym="Test Manager",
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
        # Defaults: no active call, no batch, no msg_id, no tracked messages
        self.call_state.has_active_call.return_value = False
        self.session.get_batch.return_value = None
        self.session.get_msg_id.return_value = None
        self.session.get_msg_ids.return_value = []
        self.session.get_call_topic_thread_id.return_value = None
        self.batch_service.resume_batch.return_value = None
        # Phase S1b: topic services + selection contact reader
        self.call_topic = AsyncMock(spec=CallTopicEnsurer)
        self.call_topic.ensure_call_topic.return_value = 7777  # thread_id
        self.potential_topic = AsyncMock(spec=PotentialTopicEnsurer)
        self.potential_topic.ensure_potential_topic.return_value = 8888
        self.contact_selection = AsyncMock(spec=ContactSelectionReader)
        self.contact_selection.has_candidates_in_pipeline.return_value = False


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

    @provide
    def call_topic(self) -> CallTopicEnsurer:
        return self._holder.call_topic

    @provide
    def potential_topic(self) -> PotentialTopicEnsurer:
        return self._holder.potential_topic

    @provide
    def contact_selection(self) -> ContactSelectionReader:
        return self._holder.contact_selection


def _make_contact(contact_id: int, name: str) -> Contact:
    now = datetime.now(UTC)
    return Contact(
        id=contact_id,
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
    async def test_start_shows_onboarding(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            bot.assert_last_bot_message_has_button("Далее")

    async def test_returning_trainee_sees_full_onboarding(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Even with last_contact_id set, /start shows step 1."""
        holder.session.get_last_contact_id.return_value = 999
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Готовы продолжить" not in last.text
            bot.assert_last_bot_message_has_button("Далее")

    async def test_start_resets_session_not_call_state(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start calls session.reset_keep_cursor() but NOT call_state.reset()."""
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

        holder.session.reset_keep_cursor.assert_awaited_once_with(DEFAULT_USER_ID)
        holder.call_state.reset.assert_not_awaited()
