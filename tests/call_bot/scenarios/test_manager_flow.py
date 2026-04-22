"""Scenario tests — full trainee flow with MockTelegramBot."""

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
from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone
from call_bot.models.enums import CallResult
from call_bot.repositories.protocols import (
    ContactByIdReader,
    ContactCallMarker,
    ContactDispositionWriter,
)
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.batch_service import BatchService
from call_bot.services.call_service import CallService
from call_bot.services.protocols import (
    BatchFetcher,
    CallHistoryReader,
    CallHistoryRefresher,
    CallInitiator,
    CardDataFetcher,
    ContactCaller,
)
from libs.config import Settings
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import (
    ManagerAuthChecker,
    ManagerRoleReader,
)
from libs.telegram.protocols import CallTopicEnsurer, PotentialTopicEnsurer
from main import create_dp
from potential.repositories.protocols import ContactPotentialReader
from tests.mock_server import MockTelegramBot

DEFAULT_USER_ID = 123456789


def _make_test_manager(sip_line: str | None = "10884") -> Manager:
    return Manager(
        id=1,
        telegram_id=DEFAULT_USER_ID,
        pseudonym="Test Manager",
        real_name=None,
        sip_line=sip_line,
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
        self.call_history = AsyncMock(spec=CallHistoryReader)
        self.session = AsyncMock(spec=RedisTraineeSession)
        self.call_state = AsyncMock(spec=RedisCallState)
        self.card_fetcher = AsyncMock(spec=CardDataFetcher)
        self.call_marker = AsyncMock(spec=ContactCallMarker)
        self.disposition_writer = AsyncMock(spec=ContactDispositionWriter)
        self.settings = Settings(
            bot_token="test",
            supabase_url="http://test",
            supabase_key="test",
            database_url="postgresql://localhost/test",
            debug=True,
        )
        self.manager_auth.get_by_telegram_id.return_value = _make_test_manager()
        self.manager_role.get_active_by_role.return_value = [_make_test_manager()]
        self.batch_service.calc_start_position.return_value = 0
        # Defaults: no active call, no batch in session, no tracked messages
        self.call_state.has_active_call.return_value = False
        self.call_state.get_batch_states.return_value = {}
        self.call_state.get_state.return_value = ContactState()
        self.session.get_batch.return_value = None
        self.session.get_msg_ids.return_value = []
        self.batch_service.resume_batch.return_value = None
        self.session.get_last_contact_id.return_value = None
        # Track msg_id: save_msg_id stores, get_msg_id returns stored value
        self._stored_msg_id: int | None = None
        self.session.save_msg_id.side_effect = self._save_msg_id
        self.session.get_msg_id.side_effect = self._get_msg_id
        # Track onboarding step
        self._onboarding_step: int | None = None
        self.session.save_onboarding_step.side_effect = self._save_onboarding_step
        self.session.get_onboarding_step.side_effect = self._get_onboarding_step
        # Phase S1b: topic ensurers + potential contact reader
        self.call_topic = AsyncMock(spec=CallTopicEnsurer)
        self.call_topic.ensure_call_topic.return_value = 7777
        self.potential_topic = AsyncMock(spec=PotentialTopicEnsurer)
        self.potential_topic.ensure_potential_topic.return_value = 8888
        self.contact_selection = AsyncMock(spec=ContactPotentialReader)
        self.contact_selection.has_candidates_in_pipeline.return_value = False
        self.session.get_call_topic_thread_id.return_value = None
        # Default card_fetcher returns CardData with tracked msg_id
        self._default_contact: Contact | None = None
        self._default_call_state = ContactState()

    async def _save_msg_id(self, _tid: int, msg_id: int) -> None:
        self._stored_msg_id = msg_id

    async def _get_msg_id(self, _tid: int) -> int | None:
        return self._stored_msg_id

    async def _save_onboarding_step(
        self,
        _tid: int,
        step: int,
    ) -> None:
        self._onboarding_step = step

    async def _get_onboarding_step(self, _tid: int) -> int | None:
        return self._onboarding_step

    def set_card_contact(
        self,
        contact: Contact,
        call_state: ContactState | None = None,
        phones: list[ContactPhone] | None = None,
    ) -> None:
        """Configure card_fetcher to return CardData with tracked msg_id."""
        state = call_state or ContactState()
        card_phones = (
            phones if phones is not None else _make_phones(contact_id=contact.id)
        )

        async def _get_card_data(_tid: int, _cid: int) -> CardData:
            return CardData(
                contact=contact,
                call_state=state,
                msg_id=self._stored_msg_id,
                phones=card_phones,
            )

        self.card_fetcher.get_card_data.side_effect = _get_card_data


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
    def disposition_writer(self) -> ContactDispositionWriter:
        return self._holder.disposition_writer

    @provide
    def call_service(self) -> AnyOf[CallService, ContactCaller, CallHistoryRefresher]:
        return CallService(
            call_initiator=self._holder.call_initiator,
            call_history=self._holder.call_history,
            call_state=self._holder.call_state,
            call_marker=self._holder.call_marker,
            disposition_writer=self._holder.disposition_writer,
            manager_reader=self._holder.manager_auth,
        )

    @provide
    def call_topic(self) -> CallTopicEnsurer:
        return self._holder.call_topic

    @provide
    def potential_topic(self) -> PotentialTopicEnsurer:
        return self._holder.potential_topic

    @provide
    def contact_selection(self) -> ContactPotentialReader:
        return self._holder.contact_selection


_PHONE_NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _make_contact(
    contact_id: int,
    name: str | None = None,
) -> Contact:
    now = datetime.now(UTC)
    return Contact(
        id=contact_id,
        name=name,
        created_at=now,
        updated_at=now,
    )


def _make_phones(
    phone: str = "+79001111111",
    contact_id: int = 1,
) -> list[ContactPhone]:
    return [
        ContactPhone(
            id=1,
            contact_id=contact_id,
            phone=phone,
            is_primary=True,
            created_at=_PHONE_NOW,
        ),
    ]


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
    # S4b: feature discovery moved from create_dp() to lifespan.
    for r in await discover_call_features(container):
        dp.include_router(r)
    yield dp
    await container.close()


class TestManagerFullFlow:
    """Full trainee flow: /start -> onboarding -> contact -> call -> result."""

    async def test_start_shows_onboarding(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> step 1 with 'Далее →' button."""
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "🔵" in last.text  # contacts step
            bot.assert_last_bot_message_has_button("Далее")

    async def test_onboarding_to_batch_list(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> 'Понятно' -> batch list with contacts."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    async def test_contact_card_initial_state(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> INITIAL state with buttons."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]
        holder.set_card_contact(contact)

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("1")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79001111111" in last.text
            bot.assert_last_bot_message_has_button("Позвонить")
            bot.assert_last_bot_message_has_button("К списку")

    async def test_call_button_initiates_call(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> Позвонить -> call initiated."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]
        holder.set_card_contact(contact)

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("1")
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

    async def test_back_to_list_from_initial_state(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> back -> batch list."""
        contact = _make_contact(3, "Elena")
        holder.batch_service.load_batch.return_value = [contact]
        holder.set_card_contact(contact)

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            holder.session.get_batch.return_value = [3]
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("1")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Elena" in last.text

            await bot.click_button_by_text("К списку")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    async def test_multiple_contacts_in_batch(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> batch with 3 contacts."""
        contacts = [
            _make_contact(1, "Anna"),
            _make_contact(2, "Maria"),
            _make_contact(3, "Elena"),
        ]
        holder.batch_service.load_batch.return_value = contacts

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "(0/3" in last.text

    async def test_empty_batch_shows_exhausted(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> 'Понятно' -> exhausted message."""
        holder.batch_service.load_batch.side_effect = BatchExhaustedError()

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "контактов нет" in last.text


class TestManagerAccessDenied:
    """Access middleware blocks unauthorized users."""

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

    async def test_deactivated_manager_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Deactivated manager sends /start -> 'deactivated' reply."""
        holder.manager_auth.get_by_telegram_id.return_value = Manager(
            id=1,
            telegram_id=DEFAULT_USER_ID,
            pseudonym="Test Manager",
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

    async def test_junk_message_blocked_after_dialog_open(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> 'Понятно' -> junk text -> 'can't write'."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            bot_messages_before = len(bot.get_bot_messages())

            await bot.send_message("hello junk text")

            bot_messages_after = bot.get_bot_messages()
            assert len(bot_messages_after) > bot_messages_before
            last = bot_messages_after[-1]
            assert last.text is not None
            assert "кнопки меню" in last.text.lower()


class TestManagerNewBatch:
    """New batch button loads fresh contacts after processing all."""

    async def test_new_batch_after_all_processed(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """All contacts processed -> 'New batch' -> fresh batch loaded."""
        contact1 = _make_contact(1, "Anna")
        contact2 = _make_contact(2, "Maria")
        new_contact = _make_contact(3, "Elena")

        holder.batch_service.load_batch.return_value = [contact1, contact2]
        holder.batch_service.release_and_get_batch.return_value = [new_contact]
        # All contacts processed — batch list shows "New batch" button
        holder.call_state.get_batch_states.return_value = {
            1: ContactState(result=CallResult.ANSWER, seconds_talk=10),
            2: ContactState(result=CallResult.ANSWER, seconds_talk=5),
        }

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

            # Simulate batch saved in session for new_batch handler
            holder.session.get_batch.return_value = [1, 2]
            holder.session.get_last_contact_id.return_value = 2
            # All contacts must be processed for new_batch to unblock
            holder.call_state.get_batch_states.return_value = {
                1: ContactState(result=CallResult.ANSWER, seconds_talk=10),
                2: ContactState(result=CallResult.ANSWER, seconds_talk=5),
            }

            await bot.click_button_by_text("Новый список")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "(0/1" in last.text


class TestManagerCallErrors:
    """Call error scenarios — SIP missing, SIP errors."""

    async def test_call_with_no_sip_line(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> call -> SIP error (no sip_line)."""
        holder.manager_auth.get_by_telegram_id.return_value = _make_test_manager(
            sip_line=None,
        )
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]
        holder.set_card_contact(contact)

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("1")
            await bot.click_button_by_text("Позвонить")

            holder.call_initiator.direct_call.assert_not_called()

            # Error text shown on card, not popup (🛑 = requires manager intervention)
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "🛑" in last.text

    async def test_call_sip_not_found_error(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> SipNotFoundError -> error on card."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]
        holder.set_card_contact(contact)
        holder.call_initiator.direct_call.side_effect = SipNotFoundError(sip="10001")

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("1")
            await bot.click_button_by_text("Позвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "🛑" in last.text

    async def test_call_sip_not_ready_error(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> contact -> SipNotReadyError -> error on card."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]
        holder.set_card_contact(contact)
        holder.call_initiator.direct_call.side_effect = SipNotReadyError(sip="10001")

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("1")
            await bot.click_button_by_text("Позвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "⚠️" in last.text

    async def test_call_error_sip_not_found_shows_call_button(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """SIP_NOT_FOUND error -> call button shown (manager can fix SIP and retry)."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]
        holder.set_card_contact(contact)
        holder.call_initiator.direct_call.side_effect = SipNotFoundError(sip="10001")

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("1")
            await bot.click_button_by_text("Позвонить")

            # SIP_NOT_FOUND = 🛑 category — call button shown (retry after SIP fix)
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79001111111" in last.text
            assert "🛑" in last.text
            bot.assert_last_bot_message_has_button("Позвонить")
            bot.assert_last_bot_message_has_button("К списку")


class TestManagerEdgeCases:
    """Edge case scenarios — errors during normal flow."""

    async def test_contact_not_found_during_card_view(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Contact deleted between batch load and card view -> toast alert."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]
        holder.card_fetcher.get_card_data.side_effect = ContactNotFoundError(
            contact_id=1
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("1")

            # Should get toast alert, not crash
            answers = bot.get_callback_answers()
            assert len(answers) >= 1

    async def test_new_batch_exhausted_shows_alert(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """All processed -> 'New batch' -> BatchExhaustedError -> toast alert."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]
        holder.batch_service.release_and_get_batch.side_effect = BatchExhaustedError()
        # All contacts processed
        holder.call_state.get_batch_states.return_value = {
            1: ContactState(result=CallResult.ANSWER, seconds_talk=10),
        }

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")

            # Set session data for new_batch handler
            holder.session.get_batch.return_value = [1]
            holder.session.get_last_contact_id.return_value = 1

            # Click new batch — should get toast, not crash
            await bot.click_button_by_text("Новый список")

            answers = bot.get_callback_answers()
            assert any(a.data.get("text") for a in answers)


class TestManagerStrictScenarios:
    """Strict scenarios — assert exact text, ALL buttons (present AND absent)."""

    async def test_calling_state(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """After call -> CALLING: 'Звонок идёт', cancel button only."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]
        holder.set_card_contact(contact)

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("1")
            await bot.click_button_by_text("Позвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Звонок идёт" in last.text
            bot.assert_last_bot_message_has_NO_button("Позвонить")
            bot.assert_last_bot_message_has_NO_button("Перезвонить")
            bot.assert_last_bot_message_has_NO_button("К списку")

    async def test_wrong_phone_scenario(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """WRONG_PHONE -> error text, no call button, back only, 📵 in list."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]
        holder.set_card_contact(contact)
        holder.call_initiator.direct_call.side_effect = WrongPhoneError(
            phone="+79001111111"
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("1")
            await bot.click_button_by_text("Позвонить")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "⚠️" in last.text
            assert "Номер неверный" in last.text
            bot.assert_last_bot_message_has_NO_button("Позвонить")
            bot.assert_last_bot_message_has_NO_button("Перезвонить")
            bot.assert_last_bot_message_has_button("К списку")


class TestManagerStartReEntry:
    """Re-entry /start and call protection scenarios."""

    async def test_start_reentry_restarts_dialog(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> onboarding -> batch -> /start again -> onboarding again."""
        contact = _make_contact(1, "Anna")
        holder.batch_service.load_batch.return_value = [contact]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Далее")
            await bot.click_button_by_text("Понятно")

            # Batch list shown
            last = bot.get_last_bot_message()
            assert last is not None
            assert "Контакты для обзвона" in (last.text or "")

            # Send /start again — should restart onboarding
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # New trainee flow restarts — step 1 with "Далее"
            bot.assert_last_bot_message_has_button("Далее")
