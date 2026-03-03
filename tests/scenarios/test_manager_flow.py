"""Scenario tests — full manager dialog flow with MockTelegramBot."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.models.contact import Contact
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.services.batch_service import BatchService
from call_bot.services.call_result_service import CallResultService
from call_bot.services.protocols import ContactReader, ManagerReader
from call_bot.services.results import CallResult
from main import create_dp
from tests.mock_server import MockTelegramBot

DEFAULT_USER_ID = 123456789


def _make_test_manager() -> Manager:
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
    def __init__(self) -> None:
        self.batch_service = AsyncMock(spec=BatchService)
        self.call_result_service = AsyncMock(spec=CallResultService)
        self.contact_reader = AsyncMock(spec=ContactReader)
        self.manager_reader = AsyncMock(spec=ManagerReader)
        self.manager_reader.get_by_telegram_id.return_value = _make_test_manager()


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
    def manager_reader(self) -> ManagerReader:
        return self._holder.manager_reader


def _make_contact(
    contact_id: int,
    phone: str,
    name: str | None = None,
) -> Contact:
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
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


class TestManagerFullFlow:
    """Full manager flow: /start → contact → result → done."""

    @pytest.mark.asyncio
    async def test_start_to_reached(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start → click contact → Результат → Дозвонилась → back to list."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact
        holder.call_result_service.record.return_value = CallResult(
            contact_id=1,
            status="called",
        )

        async with MockTelegramBot(dp) as bot:
            # Step 1: /start → batch list
            await bot.send_message("/start")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

            # Step 2: click contact → contact card
            await bot.click_button_by_text("Anna")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79001111111" in last.text
            holder.contact_reader.get_by_id.assert_called_with(1)

            # Step 3: click Результат → result buttons
            await bot.click_button_by_text("Результат")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Результат звонка" in last.text

            # Step 4: click Дозвонилась → back to batch list
            await bot.click_button_by_text("Дозвонилась")
            holder.call_result_service.record.assert_called_once_with(
                contact_id=1,
                reached=True,
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    @pytest.mark.asyncio
    async def test_start_to_not_reached(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> contact -> result -> not reached."""
        contact = _make_contact(2, "+79002222222", "Maria")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact
        holder.call_result_service.record.return_value = CallResult(
            contact_id=2,
            status="not_reached",
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Maria")
            await bot.click_button_by_text("Результат")
            await bot.click_button_by_text("Не дозвонилась")

            holder.call_result_service.record.assert_called_once_with(
                contact_id=2,
                reached=False,
            )

    @pytest.mark.asyncio
    async def test_back_to_list_from_card(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> contact -> back button -> batch list."""
        contact = _make_contact(3, "+79003333333", "Elena")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Elena")

            # Verify contact card is shown
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79003333333" in last.text

            # Click back
            await bot.click_button_by_text("К списку")

            # Back to batch list
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

            # No call result recorded
            holder.call_result_service.record.assert_not_called()

    @pytest.mark.asyncio
    async def test_phone_shown_when_name_is_none(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start with nameless contact → phone used as display."""
        contact = _make_contact(4, "+79004444444")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            # Button should show phone instead of name
            await bot.click_button_by_text("+79004444444")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79004444444" in last.text

    @pytest.mark.asyncio
    async def test_multiple_contacts_in_batch(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start with 3 contacts → all shown as buttons."""
        contacts = [
            _make_contact(1, "+79001111111", "Anna"),
            _make_contact(2, "+79002222222", "Maria"),
            _make_contact(3, "+79003333333", "Elena"),
        ]
        holder.batch_service.get_batch.return_value = contacts
        holder.contact_reader.get_by_id.return_value = contacts[1]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "(3)" in last.text

            # Click second contact
            await bot.click_button_by_text("Maria")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79002222222" in last.text

    @pytest.mark.asyncio
    async def test_empty_batch_shows_exhausted(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start with no contacts → shows exhausted message."""
        from call_bot.errors import BatchExhaustedError

        holder.batch_service.get_batch.side_effect = BatchExhaustedError()

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Нет контактов" in last.text
