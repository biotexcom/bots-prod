"""Smoke tests — full bot wiring with MockTelegramBot."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.models.contact import Contact
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.services.batch_service import BatchService
from call_bot.services.call_result_service import CallResultService
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ContactReader, ManagerReader
from call_bot.services.results import ImportResult
from main import create_dp
from tests.mock_server import MockTelegramBot

OWNER_ID = 123456789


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
        self.call_result_service = AsyncMock(spec=CallResultService)
        self.contact_reader = AsyncMock(spec=ContactReader)
        self.import_service = AsyncMock(spec=ImportService)
        self.manager_reader = AsyncMock(spec=ManagerReader)
        self.manager_reader.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner() if tid == OWNER_ID else None
        )


class _MockProvider(Provider):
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

    @provide
    def import_service(self) -> ImportService:
        return self._holder.import_service

    @provide
    def manager_reader(self) -> ManagerReader:
        return self._holder.manager_reader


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
    dp = create_dp()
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


class TestAdminFlow:
    @pytest.mark.asyncio
    async def test_upload_csv_full_flow(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        holder.import_service.import_csv.return_value = ImportResult(
            total=10,
            imported=10,
            skipped=0,
            errors=[],
        )

        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
            await bot.send_message("/upload")
            await bot.send_document(
                file_name="contacts.csv",
                mime_type="text/csv",
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "10" in last.text
