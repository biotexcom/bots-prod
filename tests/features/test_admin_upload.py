"""Tests for admin /upload handler -- CSV import flow."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.errors import ImportValidationError
from call_bot.features.admin_upload import setup as setup_admin_upload
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ManagerReader
from call_bot.services.results import ImportResult
from tests.mock_server import MockTelegramBot

OWNER_ID = 123456789
NON_OWNER_ID = 999999999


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
    """Holds all mock dependencies for admin handler tests."""

    def __init__(self) -> None:
        self.import_service = AsyncMock(spec=ImportService)
        self.manager_reader = AsyncMock(spec=ManagerReader)
        # By default, OWNER_ID is an active owner
        self.manager_reader.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner() if tid == OWNER_ID else None
        )


class _MockProvider(Provider):
    """Test DI provider that returns mocks from MockHolder."""

    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def import_service(self) -> ImportService:
        return self._holder.import_service

    @provide
    def manager_reader(self) -> ManagerReader:
        return self._holder.manager_reader


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    """Create dispatcher with admin router and test DI."""
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(setup_admin_upload())
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


class TestUploadCommand:
    @pytest.mark.asyncio
    async def test_upload_asks_for_csv(
        self,
        dp: Dispatcher,
    ) -> None:
        """Owner sends /upload -> bot asks for CSV file."""
        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
            await bot.send_message("/upload")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "CSV" in last.text

    @pytest.mark.asyncio
    async def test_non_owner_ignored(
        self,
        dp: Dispatcher,
    ) -> None:
        """Non-owner sends /upload -> no response."""
        async with MockTelegramBot(dp, user_id=NON_OWNER_ID) as bot:
            await bot.send_message("/upload")

            last = bot.get_last_bot_message()
            assert last is None


class TestCsvUpload:
    @pytest.mark.asyncio
    async def test_csv_upload_success(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Owner uploads CSV -> bot shows import result."""
        holder.import_service.import_csv.return_value = ImportResult(
            total=50,
            imported=45,
            skipped=5,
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
            assert "45" in last.text
            assert "50" in last.text

    @pytest.mark.asyncio
    async def test_csv_upload_calls_service(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Handler downloads file and passes bytes to ImportService."""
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

            holder.import_service.import_csv.assert_called_once()
            args = holder.import_service.import_csv.call_args
            assert isinstance(args[0][0], bytes)

    @pytest.mark.asyncio
    async def test_csv_upload_validation_error(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """ImportValidationError -> bot shows error message."""
        holder.import_service.import_csv.side_effect = ImportValidationError(
            "CSV must contain a 'phone' column",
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
            assert "phone" in last.text

    @pytest.mark.asyncio
    async def test_non_document_in_waiting_state(
        self,
        dp: Dispatcher,
    ) -> None:
        """Owner sends text while waiting for CSV -> reminder."""
        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
            await bot.send_message("/upload")
            await bot.send_message("hello")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "csv" in last.text.lower()

    @pytest.mark.asyncio
    async def test_non_csv_document_rejected(
        self,
        dp: Dispatcher,
    ) -> None:
        """Owner sends PDF while waiting for CSV -> rejection."""
        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
            await bot.send_message("/upload")
            await bot.send_document(
                file_name="report.pdf",
                mime_type="application/pdf",
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "csv" in last.text.lower()

    @pytest.mark.asyncio
    async def test_state_cleared_after_success(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """FSM state is cleared after successful import."""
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

            await bot.send_message("hello after import")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "10" in last.text

    @pytest.mark.asyncio
    async def test_document_without_filename_rejected(
        self,
        dp: Dispatcher,
    ) -> None:
        """Document with no file_name is treated as non-csv."""
        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
            await bot.send_message("/upload")
            await bot.send_document(
                file_name=None,
                mime_type="application/octet-stream",
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "csv" in last.text.lower()
