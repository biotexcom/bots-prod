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

from call_bot.errors import (
    BatchExhaustedError,
    ContactNotFoundError,
    SipNotFoundError,
    SipNotReadyError,
    WrongPhoneError,
)
from call_bot.models.contact import Contact
from call_bot.repositories.protocols import ContactByIdReader
from call_bot.services.batch_service import BatchService
from call_bot.services.call_poller import CallPollerService
from call_bot.services.protocols import (
    BatchFetcher,
    CallInitiator,
    CallPollerEnsurer,
    WebhookResultConsumer,
)
from call_bot.services.webhook_result_store import CallResult, WebhookResultStore
from libs.config import CallBotConfig, Settings
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerAuthChecker, ManagerRoleReader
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
        self.poller_ensurer = AsyncMock(spec=CallPollerService)
        self.settings = Settings(
            bot_token="test",
            supabase_url="http://test",
            supabase_key="test",
            debug=True,
            call=CallBotConfig(sip_line="10884"),
        )
        self.manager_auth.get_by_telegram_id.return_value = _make_test_manager()
        self.manager_role.get_active_by_role.return_value = [_make_test_manager()]
        self.batch_service.calc_start_position.return_value = 0
        self.result_store.consume_results.return_value = {}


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
    def manager_auth(self) -> ManagerAuthChecker:
        return self._holder.manager_auth

    @provide
    def manager_role(self) -> ManagerRoleReader:
        return self._holder.manager_role

    @provide
    def call_initiator(self) -> CallInitiator:
        return self._holder.call_initiator

    @provide
    def result_store(
        self,
    ) -> AnyOf[WebhookResultStore, WebhookResultConsumer]:
        return self._holder.result_store

    @provide(scope=Scope.APP)
    def poller_ensurer(self) -> CallPollerEnsurer:
        return self._holder.poller_ensurer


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
    """Full trainee flow: /start -> onboarding -> contact -> call -> result."""

    @pytest.mark.asyncio
    async def test_start_shows_onboarding(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding with instruction text and 'Понятно' button."""
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Позвонить" in last.text
            bot.assert_last_bot_message_has_button("Понятно")

    @pytest.mark.asyncio
    async def test_onboarding_to_batch_list(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> 'Понятно' -> batch list with contacts."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    @pytest.mark.asyncio
    async def test_contact_card_initial_state(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> INITIAL state with buttons."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79001111111" in last.text
            bot.assert_last_bot_message_has_button("Позвонить")
            bot.assert_last_bot_message_has_button("К списку")

    @pytest.mark.asyncio
    async def test_call_button_initiates_call(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> Позвонить -> call initiated."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            holder.call_initiator.direct_call.assert_called_once_with(
                sip="10884",
                number="+79001111111",
                meta=f"1:{DEFAULT_USER_ID}",
            )

            # Card is still shown (in CALLING state)
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79001111111" in last.text

    @pytest.mark.asyncio
    async def test_webhook_result_transitions_to_done(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Webhook result consumed by getter transitions card to DONE."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        # Track calls to consume_results — return webhook result after call
        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            # Return result on the 3rd+ call (after on_call triggers redraw)
            if call_count >= 3:
                return {1: CallResult(unitalk_state="ANSWER", seconds_talk=15)}
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            # After call, card redraws with webhook result -> DONE state
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # DONE state shows result text and back button
            bot.assert_last_bot_message_has_button("К списку")

    @pytest.mark.asyncio
    async def test_back_to_list_from_initial_state(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> back -> batch list."""
        contact = _make_contact(3, "+79003333333", "Elena")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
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
        """/start -> onboarding -> batch with 3 contacts."""
        contacts = [
            _make_contact(1, "+79001111111", "Anna"),
            _make_contact(2, "+79002222222", "Maria"),
            _make_contact(3, "+79003333333", "Elena"),
        ]
        holder.batch_service.get_batch.return_value = contacts
        holder.contact_reader.get_by_id.return_value = contacts[1]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "(0/3" in last.text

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
        """/start -> onboarding -> 'Понятно' -> exhausted message."""
        holder.batch_service.get_batch.side_effect = BatchExhaustedError()

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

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
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "отключён" in last.text


class TestManagerContentFilter:
    """Content filter blocks junk messages in dialog."""

    @pytest.mark.asyncio
    async def test_junk_message_blocked_after_dialog_open(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> 'Понятно' -> junk text -> 'can't write'."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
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
    async def test_new_batch_after_all_processed_via_webhook(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Webhook marks all contacts -> 'New batch' -> fresh batch loaded."""
        contact1 = _make_contact(1, "+79001111111", "Anna")
        contact2 = _make_contact(2, "+79002222222", "Maria")
        new_contact = _make_contact(3, "+79003333333", "Elena")

        holder.batch_service.get_batch.side_effect = [
            [contact1, contact2],
            [new_contact],
        ]
        holder.contact_reader.get_by_id.return_value = contact1

        # First batch list (consume returns empty)
        # Then batch list getter runs again with webhook results for both contacts
        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            # On 3rd+ call (after onboarding + initial batch list), return results
            if call_count >= 3:
                return {
                    1: CallResult(unitalk_state="ANSWER", seconds_talk=10),
                    2: CallResult(unitalk_state="ANSWER", seconds_talk=5),
                }
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            # Open contact 1 and go back (to trigger re-render with webhook results)
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("К списку")

            # Now batch list has webhook results merged — all processed
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

            # Click new batch
            await bot.click_button_by_text("Новый список")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "(0/1" in last.text


class TestManagerCallErrors:
    """Call error scenarios — SIP missing, SIP errors."""

    @pytest.mark.asyncio
    async def test_call_with_no_sip_line(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> call -> SIP error on card."""
        holder.settings = Settings(
            bot_token="test",
            supabase_url="http://test",
            supabase_key="test",
            debug=True,
            call=CallBotConfig(sip_line=None),
        )

        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            holder.call_initiator.direct_call.assert_not_called()

            # Error text shown on card, not popup
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "⚠️" in last.text

    @pytest.mark.asyncio
    async def test_call_sip_not_found_error(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> SipNotFoundError -> error on card."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact
        holder.call_initiator.direct_call.side_effect = SipNotFoundError(sip="10001")

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "⚠️" in last.text

    @pytest.mark.asyncio
    async def test_call_sip_not_ready_error(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> SipNotReadyError -> error on card."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact
        holder.call_initiator.direct_call.side_effect = SipNotReadyError(sip="10001")

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "⚠️" in last.text

    @pytest.mark.asyncio
    async def test_call_error_keeps_call_button(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """SIP error -> call button remains visible for retry."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact
        holder.call_initiator.direct_call.side_effect = SipNotFoundError(sip="10001")

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            # Card remains in INITIAL state — call button still visible
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79001111111" in last.text
            bot.assert_last_bot_message_has_button("Позвонить")


class TestManagerEdgeCases:
    """Edge case scenarios — errors during normal flow."""

    @pytest.mark.asyncio
    async def test_contact_not_found_during_card_view(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Contact deleted between batch load and card view -> fallback card."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.side_effect = ContactNotFoundError(contact_id=1)

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Should show "not found" text, not crash
            bot.assert_last_bot_message_has_button("К списку")

    @pytest.mark.asyncio
    async def test_new_batch_exhausted_shows_alert(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """All processed -> 'New batch' -> BatchExhaustedError -> toast alert."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.side_effect = [
            [contact],  # First batch
            BatchExhaustedError(),  # New batch attempt
        ]
        holder.contact_reader.get_by_id.return_value = contact

        # Webhook marks contact as reached
        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            if call_count >= 3:
                return {1: CallResult(unitalk_state="ANSWER", seconds_talk=10)}
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            # Open contact and back to trigger webhook merge
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("К списку")

            # Click new batch — should get toast, not crash
            await bot.click_button_by_text("Новый список")

            answers = bot.get_callback_answers()
            assert any(a.data.get("show_alert") for a in answers)

    @pytest.mark.asyncio
    async def test_redis_failure_in_getter_still_renders(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """consume_results() raises -> getter falls back, dialog renders."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.result_store.consume_results.side_effect = ConnectionError("Redis down")

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Dialog should still render despite Redis failure
            assert "Контакты для обзвона" in last.text


class TestManagerStrictScenarios:
    """Strict scenarios — assert exact text, ALL buttons (present AND absent)."""

    @pytest.mark.asyncio
    async def test_calling_state(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """After call -> CALLING: 'Звонок идёт', no buttons."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Звонок идёт" in last.text
            bot.assert_last_bot_message_has_NO_button("Позвонить")
            bot.assert_last_bot_message_has_NO_button("Перезвонить")
            bot.assert_last_bot_message_has_NO_button("К списку")
            bot.assert_last_bot_message_has_button("❗❗❗ Сбросить ожидание")

    @pytest.mark.asyncio
    async def test_answer_result(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Webhook ANSWER -> '✅ Дозвонилась', no call/retry, has back."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            if call_count >= 3:
                return {1: CallResult(unitalk_state="ANSWER", seconds_talk=15)}
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "✅" in last.text
            assert "Дозвонилась" in last.text
            assert "15" in last.text
            bot.assert_last_bot_message_has_NO_button("Позвонить")
            bot.assert_last_bot_message_has_NO_button("Перезвонить")
            bot.assert_last_bot_message_has_button("К списку")

    @pytest.mark.asyncio
    async def test_noanswer_retry_flow(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """NOANSWER -> retry button -> immediately calls -> ANSWER."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            if call_count == 3:
                return {1: CallResult(unitalk_state="NOANSWER", seconds_talk=0)}
            if call_count >= 4:
                return {1: CallResult(unitalk_state="ANSWER", seconds_talk=20)}
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            # NOANSWER result
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Абонент не ответил" in last.text
            bot.assert_last_bot_message_has_button("Перезвонить")
            bot.assert_last_bot_message_has_NO_button("Позвонить")
            bot.assert_last_bot_message_has_button("К списку")

            # Retry — immediately calls and gets ANSWER
            await bot.click_button_by_text("Перезвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "✅" in last.text
            assert "Дозвонилась" in last.text

    @pytest.mark.asyncio
    async def test_noanswer_retry_limit(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """NOANSWER -> retry (immediately calls) -> NOANSWER -> no retry, only back."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            if call_count == 3:
                return {1: CallResult(unitalk_state="NOANSWER", seconds_talk=0)}
            if call_count >= 4:
                return {1: CallResult(unitalk_state="NOANSWER", seconds_talk=0)}
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            # First NOANSWER — retry available
            bot.assert_last_bot_message_has_button("Перезвонить")

            # Retry — immediately calls again, gets second NOANSWER
            await bot.click_button_by_text("Перезвонить")

            # Second NOANSWER — retry exhausted
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Абонент не ответил" in last.text
            bot.assert_last_bot_message_has_NO_button("Перезвонить")
            bot.assert_last_bot_message_has_NO_button("Позвонить")
            bot.assert_last_bot_message_has_button("К списку")

    @pytest.mark.asyncio
    async def test_busy_retry_flow(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """BUSY -> retry -> ANSWER."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            if call_count == 3:
                return {1: CallResult(unitalk_state="BUSY", seconds_talk=0)}
            if call_count >= 5:
                return {1: CallResult(unitalk_state="ANSWER", seconds_talk=10)}
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Абонент занят" in last.text
            bot.assert_last_bot_message_has_button("Перезвонить")
            bot.assert_last_bot_message_has_NO_button("Позвонить")

    @pytest.mark.asyncio
    async def test_fail_retry_flow(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """FAIL -> retry available."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            if call_count >= 3:
                return {1: CallResult(unitalk_state="FAIL", seconds_talk=0)}
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Соединение не удалось" in last.text
            bot.assert_last_bot_message_has_button("Перезвонить")
            bot.assert_last_bot_message_has_NO_button("Позвонить")

    @pytest.mark.asyncio
    async def test_list_icons_after_results(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """List shows ✅ for ANSWER, 🔄 for NOANSWER retry=0."""
        contacts = [
            _make_contact(1, "+79001111111", "Anna"),
            _make_contact(2, "+79002222222", "Maria"),
        ]
        holder.batch_service.get_batch.return_value = contacts
        holder.contact_reader.get_by_id.return_value = contacts[0]

        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            if call_count >= 3:
                return {
                    1: CallResult(unitalk_state="ANSWER", seconds_talk=10),
                    2: CallResult(unitalk_state="NOANSWER", seconds_talk=0),
                }
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            # Open and close contact to trigger webhook merge
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("К списку")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # ✅ for ANSWER contact
            bot.assert_last_bot_message_has_button("✅ 1")
            # 🔄 for NOANSWER retry=0 contact
            bot.assert_last_bot_message_has_button("🔄 2")

    @pytest.mark.asyncio
    async def test_processed_count_progression(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """(0/1) -> NOANSWER still (0/1) -> retry calls -> (1/1)."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            # Return NOANSWER on 3rd call (after onboarding batch + card open)
            if call_count == 3:
                return {1: CallResult(unitalk_state="NOANSWER", seconds_talk=0)}
            # Return NOANSWER again after retry call (6th+ call)
            if call_count >= 6:
                return {1: CallResult(unitalk_state="NOANSWER", seconds_talk=0)}
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            # Initial: 0/1 processed
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "(0/1" in last.text

            # Call -> NOANSWER
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")
            await bot.click_button_by_text("К списку")

            # Still 0/1 — NOANSWER retry=0 is not processed
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "(0/1" in last.text

            # Open contact -> DONE_RETRY -> click retry (immediately calls again)
            await bot.click_button_by_text("🔄 1")
            bot.assert_last_bot_message_has_button("Перезвонить")
            await bot.click_button_by_text("Перезвонить")

            # NOANSWER again, retry exhausted (retry_count=1, _MAX_RETRIES=1)
            bot.assert_last_bot_message_has_NO_button("Перезвонить")
            await bot.click_button_by_text("К списку")

            # Now 1/1 — retry exhausted
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "(1/1" in last.text

    @pytest.mark.asyncio
    async def test_wrong_phone_scenario(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """WRONG_PHONE -> error text, no call/retry, back only, 📵 in list."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact
        holder.call_initiator.direct_call.side_effect = WrongPhoneError(
            phone="+79001111111"
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "⚠️" in last.text
            assert "Номер неверный" in last.text
            bot.assert_last_bot_message_has_NO_button("Позвонить")
            bot.assert_last_bot_message_has_NO_button("Перезвонить")
            bot.assert_last_bot_message_has_button("К списку")

            # Back to list — icon should be 📵
            await bot.click_button_by_text("К списку")
            bot.assert_last_bot_message_has_button("📵 1")

    @pytest.mark.asyncio
    async def test_button_text_call_vs_retry(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Initial: 'Позвонить', NOANSWER: 'Перезвонить', retry click: CALLING state."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            # Return NOANSWER only on the 3rd call (after call button click)
            if call_count == 3:
                return {1: CallResult(unitalk_state="NOANSWER", seconds_talk=0)}
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")

            # Initial: "Позвонить"
            bot.assert_last_bot_message_has_button("Позвонить")
            bot.assert_last_bot_message_has_NO_button("Перезвонить")

            await bot.click_button_by_text("Позвонить")

            # NOANSWER — has retry button (RETRY_BUTTON, not CALL_BUTTON)
            bot.assert_last_bot_message_has_button("Перезвонить")

            # Click retry → immediately calls → CALLING state (no buttons)
            await bot.click_button_by_text("Перезвонить")
            bot.assert_last_bot_message_has_NO_button("Позвонить")
            bot.assert_last_bot_message_has_NO_button("Перезвонить")


class TestManagerStartReEntry:
    """Re-entry /start and call protection scenarios."""

    @pytest.mark.asyncio
    async def test_start_reentry_restarts_dialog(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> batch -> /start again -> onboarding again."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            # Batch list shown
            last = bot.get_last_bot_message()
            assert last is not None
            assert "Контакты для обзвона" in (last.text or "")

            # Send /start again — dialog should restart
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Позвонить" in last.text
            bot.assert_last_bot_message_has_button("Понятно")

    @pytest.mark.asyncio
    async def test_start_blocked_during_active_call(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start during active call (< 120s) -> blocked with wait message."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            # Call initiated — now send /start
            await bot.send_message("/start")

            # Should be blocked — last non-dialog message is the block reply
            messages = bot.get_bot_messages()
            texts = [m.text for m in messages if m.text]
            assert any("звонок" in t.lower() for t in texts[-3:])


class TestManagerCancelCallScenarios:
    """Phase 34: cancel button + polling fallback scenarios."""

    @pytest.mark.asyncio
    async def test_cancel_returns_to_initial(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Cancel during CALLING -> back to INITIAL with call button."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            # CALLING state — cancel button visible
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Звонок идёт" in last.text
            bot.assert_last_bot_message_has_button("❗❗❗ Сбросить ожидание")

            # Click cancel
            await bot.click_button_by_text("❗❗❗ Сбросить ожидание")

            # Back to INITIAL — call button visible, no cancel
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            bot.assert_last_bot_message_has_button("Позвонить")
            bot.assert_last_bot_message_has_button("К списку")
            bot.assert_last_bot_message_has_NO_button("❗❗❗ Сбросить ожидание")

    @pytest.mark.asyncio
    async def test_cancel_after_retry_shows_retry_button(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """NOANSWER -> retry -> CALLING -> cancel -> shows 'Перезвонить'."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            if call_count == 3:
                return {1: CallResult(unitalk_state="NOANSWER", seconds_talk=0)}
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            # NOANSWER — retry button visible
            bot.assert_last_bot_message_has_button("Перезвонить")

            # Reset consume to return empty (retry call in progress)
            holder.result_store.consume_results.side_effect = None
            holder.result_store.consume_results.return_value = {}

            # Retry — immediately goes to CALLING
            await bot.click_button_by_text("Перезвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Звонок идёт" in last.text
            bot.assert_last_bot_message_has_button("❗❗❗ Сбросить ожидание")

            # Cancel -> back to INITIAL with retry text
            await bot.click_button_by_text("❗❗❗ Сбросить ожидание")

            last = bot.get_last_bot_message()
            assert last is not None
            bot.assert_last_bot_message_has_button("Перезвонить")
            bot.assert_last_bot_message_has_button("К списку")
            bot.assert_last_bot_message_has_NO_button("❗❗❗ Сбросить ожидание")

    @pytest.mark.asyncio
    async def test_cancel_unblocks_start(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Cancel clears call_initiated_at -> /start no longer blocked."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Позвонить")

            # CALLING state — /start should be blocked
            await bot.send_message("/start")
            messages = bot.get_bot_messages()
            texts = [m.text for m in messages if m.text]
            assert any("звонок" in t.lower() for t in texts[-3:])

            # Cancel -> clears call protection
            await bot.click_button_by_text("❗❗❗ Сбросить ожидание")

            # /start should work now (restarts dialog)
            await bot.send_message("/start")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Should show onboarding or batch — not blocked
            bot.assert_last_bot_message_has_button("Понятно")
