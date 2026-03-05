"""Scenario tests — full trainee dialog flow with MockTelegramBot."""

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

from call_bot.errors import BatchExhaustedError, SipNotFoundError, SipNotReadyError
from call_bot.models.contact import Contact
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.repositories.protocols import (
    ContactByIdReader,
    ManagerAuthChecker,
    ManagerRoleReader,
)
from call_bot.services.batch_service import BatchService
from call_bot.services.protocols import (
    BatchFetcher,
    CallInitiator,
    WebhookResultConsumer,
)
from call_bot.services.webhook_result_store import WebhookResultStore
from main import create_dp
from tests.mock_server import MockTelegramBot

DEFAULT_USER_ID = 123456789


def _make_test_manager() -> Manager:
    return Manager(
        id=1,
        telegram_id=DEFAULT_USER_ID,
        name="Test Manager",
        real_name=None,
        role=ManagerRole.TRAINEE,
        is_active=True,
        sip_line="10001",
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class MockHolder:
    def __init__(self) -> None:
        self.batch_service = AsyncMock(spec=BatchService)
        self.contact_reader = AsyncMock(spec=ContactByIdReader)
        self.manager_auth = AsyncMock(spec=ManagerAuthChecker)
        self.manager_role = AsyncMock(spec=ManagerRoleReader)
        self.call_initiator = AsyncMock(spec=CallInitiator)
        self.result_store = AsyncMock(spec=WebhookResultStore)
        self.manager_auth.get_by_telegram_id.return_value = _make_test_manager()
        self.manager_role.get_active_by_role.return_value = [_make_test_manager()]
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
    def manager_auth(self) -> ManagerAuthChecker:
        return self._holder.manager_auth

    @provide
    def manager_role(self) -> ManagerRoleReader:
        return self._holder.manager_role

    @provide
    def call_initiator(self) -> CallInitiator:
        return self._holder.call_initiator

    @provide
    def result_store(self) -> AnyOf[WebhookResultStore, WebhookResultConsumer]:
        return self._holder.result_store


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
    setup_dialogs(dp)
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


class TestManagerFullFlow:
    """Full trainee flow: /start -> contact -> call -> result -> done."""

    @pytest.mark.asyncio
    async def test_start_to_reached(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> contact -> Дозвонилась -> back to list."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            # Step 1: /start -> batch list
            await bot.send_message("/start")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

            # Step 2: click contact -> contact card
            await bot.click_button_by_text("⬜ 1")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79001111111" in last.text

            # Step 3: click Дозвонилась -> back to batch list with ✅
            await bot.click_button_by_text("Дозвонилась")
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
        """/start -> contact -> not reached."""
        contact = _make_contact(2, "+79002222222", "Maria")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Не дозвонилась")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    @pytest.mark.asyncio
    async def test_call_button_initiates_call(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> contact -> Позвонить -> UnitalkService called."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("⬜ 1")

            # Click call — initiates Unitalk call, stays on card
            await bot.click_button_by_text("Позвонить")

            holder.call_initiator.direct_call.assert_called_once_with(
                sip="10001",
                number="+79001111111",
                meta=f"1:{DEFAULT_USER_ID}",
            )

            # Card is still shown (no window switch)
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79001111111" in last.text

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
            await bot.click_button_by_text("⬜ 1")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79003333333" in last.text

            await bot.click_button_by_text("К списку")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    @pytest.mark.asyncio
    async def test_multiple_contacts_in_batch(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start with 3 contacts -> all shown as numbered buttons."""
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

            await bot.click_button_by_text("⬜ 2")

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
        """/start with no contacts -> shows exhausted message."""
        holder.batch_service.get_batch.side_effect = BatchExhaustedError()

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Нет контактов" in last.text


class TestManagerAccessDenied:
    """Access middleware blocks unauthorized users."""

    @pytest.mark.asyncio
    async def test_unregistered_user_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Unknown user sends /start -> 'no access' reply."""
        holder.manager_auth.get_by_telegram_id.return_value = None

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "нет доступа" in last.text.lower()

    @pytest.mark.asyncio
    async def test_deactivated_manager_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Deactivated manager sends /start -> 'deactivated' reply."""
        holder.manager_auth.get_by_telegram_id.return_value = Manager(
            id=1,
            telegram_id=DEFAULT_USER_ID,
            name="Test Manager",
            real_name=None,
            role=ManagerRole.TRAINEE,
            is_active=False,
            sip_line="10001",
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "отключён" in last.text


class TestManagerHelp:
    """Help command returns instructions."""

    @pytest.mark.asyncio
    async def test_help_shows_instructions(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/help -> instruction text with /start mention."""
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/help")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "/start" in last.text
            assert "Позвонить" in last.text


class TestManagerContentFilter:
    """Content filter blocks junk messages in dialog."""

    @pytest.mark.asyncio
    async def test_junk_message_blocked_after_dialog_open(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> junk text -> 'can't write' reply."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            bot_messages_before = len(bot.get_bot_messages())

            await bot.send_message("hello junk text")

            bot_messages_after = bot.get_bot_messages()
            assert len(bot_messages_after) > bot_messages_before
            last = bot_messages_after[-1]
            assert last.text is not None
            assert "нельзя писать" in last.text.lower()


class TestManagerNewBatch:
    """New batch button loads fresh contacts after processing all."""

    @pytest.mark.asyncio
    async def test_new_batch_after_all_processed(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Process all contacts -> 'New batch' -> fresh batch loaded."""
        contact1 = _make_contact(1, "+79001111111", "Anna")
        contact2 = _make_contact(2, "+79002222222", "Maria")
        new_contact = _make_contact(3, "+79003333333", "Elena")

        # First call returns initial batch, second returns new batch
        holder.batch_service.get_batch.side_effect = [
            [contact1, contact2],
            [new_contact],
        ]
        holder.contact_reader.get_by_id.side_effect = (
            lambda cid: {1: contact1, 2: contact2, 3: new_contact}[cid]
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            # Mark both contacts
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Дозвонилась")
            await bot.click_button_by_text("⬜ 2")  # now "⬜ 2" (contact2 still pending)
            await bot.click_button_by_text("Не дозвонилась")

            # All processed -> "Новый список" button visible
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

            # Click new batch
            await bot.click_button_by_text("Новый список")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "(1)" in last.text  # 1 contact in new batch


class TestManagerCallErrors:
    """Call error scenarios — SIP missing, SIP errors."""

    @pytest.mark.asyncio
    async def test_call_with_no_sip_line(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> contact -> call -> SIP error alert (no sip_line)."""
        manager_no_sip = Manager(
            id=1,
            telegram_id=DEFAULT_USER_ID,
            name="Test Manager",
            real_name=None,
            role=ManagerRole.TRAINEE,
            is_active=True,
            sip_line=None,
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        )
        holder.manager_auth.get_by_telegram_id.return_value = manager_no_sip
        holder.manager_role.get_active_by_role.return_value = [manager_no_sip]

        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            # Call NOT initiated
            holder.call_initiator.direct_call.assert_not_called()

            # Alert shown with SIP error
            answers = bot.get_callback_answers()
            assert any("SIP" in a.data.get("text", "") for a in answers)

    @pytest.mark.asyncio
    async def test_call_sip_not_found_error(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> contact -> call -> SipNotFoundError -> alert."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact
        holder.call_initiator.direct_call.side_effect = SipNotFoundError(sip="10001")

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            answers = bot.get_callback_answers()
            assert any("SIP" in a.data.get("text", "") for a in answers)

    @pytest.mark.asyncio
    async def test_call_sip_not_ready_error(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> contact -> call -> SipNotReadyError -> alert."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact
        holder.call_initiator.direct_call.side_effect = SipNotReadyError(sip="10001")

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            answers = bot.get_callback_answers()
            assert any("SIP" in a.data.get("text", "").upper() for a in answers)
