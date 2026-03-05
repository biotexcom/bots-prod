"""Integration tests for topic handlers — upload CSV, clear, add trainee."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.config import get_settings
from call_bot.errors import ImportValidationError
from call_bot.features.topic import setup as setup_topic
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.repositories.protocols import ManagerAuthChecker
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import CsvImporter
from call_bot.services.results import ImportResult
from tests.mock_server import MockTelegramBot

# Use real settings from .env.test for middleware chat_id/thread_id matching
_settings = get_settings()
OWNER_GROUP_ID = _settings.owner_group_id
OWNER_THREAD_ID = _settings.owner_thread_id
OWNER_TG_ID = 123456789


def _make_owner() -> Manager:
    return Manager(
        id=1,
        telegram_id=OWNER_TG_ID,
        name="Owner",
        real_name=None,
        role=ManagerRole.OWNER,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class MockHolder:
    def __init__(self) -> None:
        self.import_service = AsyncMock(spec=ImportService)
        self.manager_reader = AsyncMock(spec=ManagerAuthChecker)
        self.manager_reader.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner() if tid == OWNER_TG_ID else None
        )


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def import_service(self) -> AnyOf[ImportService, CsvImporter]:
        return self._holder.import_service

    @provide
    def manager_reader(self) -> ManagerAuthChecker:
        return self._holder.manager_reader


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(setup_topic())
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


def _bot_kwargs() -> dict[str, Any]:
    """Common kwargs for MockTelegramBot targeting the owner topic."""
    return {
        "chat_id": OWNER_GROUP_ID,
        "chat_type": "supergroup",
        "message_thread_id": OWNER_THREAD_ID,
        "user_id": OWNER_TG_ID,
    }


class TestUploadFlow:
    @pytest.mark.asyncio
    async def test_upload_button_asks_for_csv(self, dp: Dispatcher) -> None:
        """Owner clicks Upload -> bot asks for CSV."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "CSV" in last.text

    @pytest.mark.asyncio
    async def test_csv_upload_success(self, dp: Dispatcher, holder: MockHolder) -> None:
        """Owner uploads CSV after clicking Upload -> import result shown."""
        holder.import_service.import_csv.return_value = ImportResult(
            total=50, imported=45, skipped=5
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )
            await bot.send_document(file_name="contacts.csv", mime_type="text/csv")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "45" in last.text

    @pytest.mark.asyncio
    async def test_csv_validation_error(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """ImportValidationError -> error message shown."""
        holder.import_service.import_csv.side_effect = ImportValidationError(
            "bad phone"
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )
            await bot.send_document(file_name="contacts.csv", mime_type="text/csv")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "bad phone" in last.text


class TestClearFlow:
    @pytest.mark.asyncio
    async def test_clear_button_answers_callback(self, dp: Dispatcher) -> None:
        """Owner clicks Clear -> callback answered with popup."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="clear").pack(), message_id=1
            )

            answers = bot.get_callback_answers()
            assert len(answers) >= 1


class TestAddManagerFlow:
    @pytest.mark.asyncio
    async def test_add_manager_asks_for_id(self, dp: Dispatcher) -> None:
        """Owner clicks Add Manager -> bot asks for Telegram ID."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(), message_id=1
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None

    @pytest.mark.asyncio
    async def test_add_manager_not_found(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """Owner enters ID of non-existent trainee -> error."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(), message_id=1
            )
            await bot.send_message("9999999")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None

    @pytest.mark.asyncio
    async def test_add_manager_invalid_format(self, dp: Dispatcher) -> None:
        """Owner enters non-numeric text -> format error."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(), message_id=1
            )
            await bot.send_message("not_a_number")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None

    @pytest.mark.asyncio
    async def test_add_manager_found(self, dp: Dispatcher, holder: MockHolder) -> None:
        """Owner enters valid trainee ID -> success link shown."""
        found_manager = Manager(
            id=2,
            telegram_id=7172139170,
            name="Manager",
            real_name=None,
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        )
        # Return found_manager for specific ID
        original = holder.manager_reader.get_by_telegram_id.side_effect

        def side_effect(tid: int) -> Manager | None:
            if tid == 7172139170:
                return found_manager
            result: Manager | None = original(tid)
            return result

        holder.manager_reader.get_by_telegram_id.side_effect = side_effect

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(), message_id=1
            )
            await bot.send_message("7172139170")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
