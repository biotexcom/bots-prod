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

from call_bot.config import get_settings
from call_bot.models.contact import Contact
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.repositories.protocols import (
    ContactByIdReader,
    ManagerAuthChecker,
    ManagerRoleReader,
)
from call_bot.services.batch_service import BatchService
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import (
    BatchFetcher,
    CallHistoryChecker,
    CsvImporter,
    WebhookResultConsumer,
    WebhookResultPeeker,
    WebhookResultWriter,
)
from call_bot.services.results import ImportResult
from call_bot.services.unitalk_service import UnitalkService
from call_bot.services.webhook_result_store import WebhookResultStore
from main import create_dp
from tests.mock_server import MockTelegramBot

DEFAULT_USER_ID = 123456789
OWNER_ID = DEFAULT_USER_ID
# Use real settings from .env.test for middleware chat_id/thread_id matching
_settings = get_settings()
OWNER_GROUP_ID = _settings.owner_group_id
OWNER_THREAD_ID = _settings.owner_thread_id


def _make_owner() -> Manager:
    return Manager(
        id=1,
        telegram_id=OWNER_ID,
        name="Admin",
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
        self.result_store = AsyncMock(spec=WebhookResultStore)
        self.history_checker = AsyncMock(spec=UnitalkService)
        self.manager_auth.get_by_telegram_id.return_value = _make_owner()
        self.manager_role.get_active_by_role.return_value = [_make_owner()]
        self.batch_service.calc_start_position.return_value = 0
        self.result_store.consume_results.return_value = {}


class _MockProvider(Provider):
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
    def import_service(self) -> AnyOf[ImportService, CsvImporter]:
        return self._holder.import_service

    @provide
    def manager_auth(self) -> ManagerAuthChecker:
        return self._holder.manager_auth

    @provide
    def manager_role(self) -> ManagerRoleReader:
        return self._holder.manager_role

    @provide
    def result_store(
        self,
    ) -> AnyOf[
        WebhookResultStore,
        WebhookResultConsumer,
        WebhookResultWriter,
        WebhookResultPeeker,
    ]:
        return self._holder.result_store

    @provide
    def history_checker(self) -> CallHistoryChecker:
        return self._holder.history_checker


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
    dp = create_dp(storage=MemoryStorage())
    setup_dialogs(dp)
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


class TestManagerFlow:
    @pytest.mark.asyncio
    async def test_start_shows_contacts(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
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
    @pytest.mark.asyncio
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
        name="Deactivated",
        real_name=None,
        role=ManagerRole.MANAGER,
        is_active=False,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class TestAccessControl:
    @pytest.mark.asyncio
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

    @pytest.mark.asyncio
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

    @pytest.mark.asyncio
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
    @pytest.mark.asyncio
    async def test_start_shows_onboarding(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start shows onboarding instruction with 'Понятно' button."""
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "/start" in last.text
            bot.assert_last_bot_message_has_button("Понятно")

    @pytest.mark.asyncio
    async def test_junk_message_after_start(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Manager sends junk text after /start -> ContentFilterMiddleware blocks."""
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
        ]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.send_message("random junk text")

            # The junk should not break the dialog
            # Last bot message should be a filter reply, not an error
            last = bot.get_last_bot_message()
            assert last is not None


class TestCrossFlowCoexistence:
    @pytest.mark.asyncio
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
            _make_contact(1, "+79001111111", "Anna"),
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

            last = manager_bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Onboarding shown (instruction text contains /start)
            assert "/start" in last.text
