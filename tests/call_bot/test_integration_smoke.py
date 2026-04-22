"""Smoke tests — full bot wiring with MockTelegramBot."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram_dialog import setup_dialogs
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.models.call_state import ContactState
from call_bot.models.contact import Contact
from call_bot.models.import_result import ImportResult
from call_bot.repositories.protocols import ContactByIdReader, ContactCallMarker
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.batch_service import BatchService
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import (
    BatchFetcher,
    CallInitiator,
    CardDataFetcher,
    CsvImporter,
)
from libs.config import Settings, get_settings
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerAuthChecker, ManagerRoleReader
from libs.telegram.protocols import CallTopicEnsurer, PotentialTopicEnsurer
from main import create_dp
from potential.repositories.protocols import ContactPotentialReader
from tests.mock_server import MockTelegramBot

DEFAULT_USER_ID = 123456789
OWNER_ID = DEFAULT_USER_ID
# Use real settings from .env.test for middleware chat_id/thread_id matching
_settings = get_settings()
OWNER_GROUP_ID = _settings.call.topic_group_id
OWNER_THREAD_ID = _settings.call.topic_thread_id


def _make_owner() -> Manager:
    return Manager(
        id=1,
        telegram_id=OWNER_ID,
        pseudonym="Admin",
        real_name=None,
        role=ManagerRole.OWNER,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class MockHolder:
    def __init__(self) -> None:
        self.batch_service = AsyncMock(spec=BatchService)
        self.contact_reader = AsyncMock(spec=ContactByIdReader)
        self.import_service = AsyncMock(spec=ImportService)
        self.manager_auth = AsyncMock(spec=ManagerAuthChecker)
        self.manager_role = AsyncMock(spec=ManagerRoleReader)
        self.call_initiator = AsyncMock(spec=CallInitiator)
        self.session = AsyncMock(spec=RedisTraineeSession)
        self.call_state = AsyncMock(spec=RedisCallState)
        self.card_fetcher = AsyncMock(spec=CardDataFetcher)
        self.call_marker = AsyncMock(spec=ContactCallMarker)
        self.settings = Settings(
            bot_token="test",
            supabase_url="http://test",
            supabase_key="test",
            database_url="postgresql://localhost/test",
            debug=True,
        )
        self.manager_auth.get_by_telegram_id.return_value = _make_owner()
        self.manager_role.get_active_by_role.return_value = [_make_owner()]
        self.batch_service.calc_start_position.return_value = 0
        self.call_state.has_active_call.return_value = False
        self.call_state.get_batch_states.return_value = {}
        self.call_state.get_state.return_value = ContactState()
        self.session.get_batch.return_value = None
        self.session.get_last_contact_id.return_value = None
        self.session.get_msg_id.return_value = None
        # Phase S1b: topic ensurers + potential reader
        self.call_topic = AsyncMock(spec=CallTopicEnsurer)
        self.call_topic.ensure_call_topic.return_value = 7777
        self.potential_topic = AsyncMock(spec=PotentialTopicEnsurer)
        self.potential_topic.ensure_potential_topic.return_value = 8888
        self.contact_selection = AsyncMock(spec=ContactPotentialReader)
        self.contact_selection.has_candidates_in_pipeline.return_value = False
        self.session.get_call_topic_thread_id.return_value = None


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._holder.settings

    @provide
    def batch_service(self) -> AnyOf[BatchService, BatchFetcher]:
        return self._holder.batch_service

    @provide
    def contact_reader(self) -> ContactByIdReader:
        return self._holder.contact_reader

    @provide
    def import_service(self) -> AnyOf[ImportService, CsvImporter]:
        return self._holder.import_service

    @provide
    def manager_auth(self) -> ManagerAuthChecker:
        return self._holder.manager_auth

    @provide
    def manager_role(self) -> ManagerRoleReader:
        return self._holder.manager_role

    @provide
    def call_initiator(self) -> CallInitiator:
        return self._holder.call_initiator

    @provide
    def session(self) -> RedisTraineeSession:
        return self._holder.session

    @provide
    def call_state(self) -> RedisCallState:
        return self._holder.call_state

    @provide
    def card_fetcher(self) -> CardDataFetcher:
        return self._holder.card_fetcher

    @provide
    def call_marker(self) -> ContactCallMarker:
        return self._holder.call_marker

    @provide
    def call_topic(self) -> CallTopicEnsurer:
        return self._holder.call_topic

    @provide
    def potential_topic(self) -> PotentialTopicEnsurer:
        return self._holder.potential_topic

    @provide
    def contact_selection(self) -> ContactPotentialReader:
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
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    from call_bot.features import auto_discover as discover_call_features

    dp = create_dp(storage=MemoryStorage())
    setup_dialogs(dp)
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    # Feature discovery moved from create_dp() to lifespan in S4b — tests that
    # need feature routers must include them explicitly after setup_dishka.
    for r in await discover_call_features(container):
        dp.include_router(r)
    yield dp
    await container.close()


class TestManagerFlow:
    async def test_start_shows_contacts(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "Anna"),
        ]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None


def _topic_bot_kwargs() -> dict[str, Any]:
    return {
        "chat_id": OWNER_GROUP_ID,
        "chat_type": "supergroup",
        "message_thread_id": OWNER_THREAD_ID,
        "user_id": OWNER_ID,
    }


class TestTopicFlow:
    async def test_upload_csv_via_topic(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Owner clicks upload in topic -> sends CSV -> result shown."""
        holder.import_service.import_csv.return_value = ImportResult(
            total=20, imported=18, skipped=2
        )

        async with MockTelegramBot(dp, **_topic_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )
            await bot.send_document(file_name="contacts.csv", mime_type="text/csv")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "18" in last.text


UNKNOWN_USER_ID = 777888999


def _make_deactivated_manager() -> Manager:
    return Manager(
        id=2,
        telegram_id=UNKNOWN_USER_ID,
        pseudonym="Deactivated",
        real_name=None,
        role=ManagerRole.MANAGER,
        is_active=False,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class TestAccessControl:
    async def test_unknown_user_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Unknown user sends /start -> ManagerAccessMiddleware blocks."""
        holder.manager_auth.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner() if tid == OWNER_ID else None
        )

        async with MockTelegramBot(dp, user_id=UNKNOWN_USER_ID) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            # Should get access denied, not dialog
            if last is not None and last.text is not None:
                assert "Контакты для обзвона" not in last.text
            # batch_service should NOT be called
            holder.batch_service.get_batch.assert_not_called()

    async def test_deactivated_manager_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Deactivated trainee sends /start -> blocked with message."""
        holder.manager_auth.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner()
            if tid == OWNER_ID
            else _make_deactivated_manager()
            if tid == UNKNOWN_USER_ID
            else None
        )

        async with MockTelegramBot(dp, user_id=UNKNOWN_USER_ID) as bot:
            await bot.send_message("/start")

            holder.batch_service.get_batch.assert_not_called()

    async def test_non_owner_topic_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Non-owner clicks topic menu -> blocked."""
        async with MockTelegramBot(
            dp,
            chat_id=OWNER_GROUP_ID,
            chat_type="supergroup",
            message_thread_id=OWNER_THREAD_ID,
            user_id=UNKNOWN_USER_ID,
        ) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )

            answers = bot.get_callback_answers()
            # Should get access denied popup
            assert len(answers) >= 1
            holder.import_service.import_csv.assert_not_called()


class TestManagerCommands:
    async def test_start_shows_onboarding(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start shows step 1 with 'Далее →' button."""
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            messages = bot.get_bot_messages()
            assert len(messages) >= 1
            step1 = messages[-1]
            assert step1.text is not None
            assert "🔵" in step1.text
            bot.assert_last_bot_message_has_button("Далее")

    async def test_junk_message_after_start(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Manager sends junk text after /start -> ContentFilterMiddleware blocks."""
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "Anna"),
        ]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.send_message("random junk text")

            # The junk should not break the dialog
            # Last bot message should be a filter reply, not an error
            last = bot.get_last_bot_message()
            assert last is not None


class TestCrossFlowCoexistence:
    async def test_topic_and_manager_in_same_dispatcher(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Both flows work in same Dispatcher without routing conflicts."""
        # Setup: owner uploads CSV via topic
        holder.import_service.import_csv.return_value = ImportResult(
            total=10, imported=10, skipped=0
        )
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "Anna"),
        ]

        # Flow 1: Owner uses topic
        async with MockTelegramBot(dp, **_topic_bot_kwargs()) as owner_bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await owner_bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )
            await owner_bot.send_document(
                file_name="contacts.csv", mime_type="text/csv"
            )

            holder.import_service.import_csv.assert_called_once()

        # Flow 2: Manager uses private chat — /start shows onboarding
        async with MockTelegramBot(dp) as manager_bot:
            await manager_bot.send_message("/start")

            messages = manager_bot.get_bot_messages()
            # Step 1 message with "Далее →"
            assert len(messages) >= 1
            step1 = messages[-1]
            assert step1.text is not None
            assert "🔵" in step1.text
