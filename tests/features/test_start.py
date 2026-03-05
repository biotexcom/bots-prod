"""Tests for /start handler -- launches trainee dialog."""

import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram_dialog import setup_dialogs
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.features.trainee import setup as setup_manager
from call_bot.features.trainee.handlers.start import _START_BLOCK_TIMEOUT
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
    CallHistoryChecker,
    WebhookResultConsumer,
    WebhookResultPeeker,
    WebhookResultWriter,
)
from call_bot.services.unitalk_service import UnitalkService
from call_bot.services.webhook_result_store import WebhookResultStore
from tests.mock_server import MockTelegramBot

DEFAULT_USER_ID = 123456789
_MOCK_BOT_ID = 1234567890


def _make_manager() -> Manager:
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
    """Holds all mock dependencies for handler tests."""

    def __init__(self) -> None:
        self.batch_service = AsyncMock(spec=BatchService)
        self.contact_reader = AsyncMock(spec=ContactByIdReader)
        self.manager_auth = AsyncMock(spec=ManagerAuthChecker)
        self.manager_role = AsyncMock(spec=ManagerRoleReader)
        self.result_store = AsyncMock(spec=WebhookResultStore)
        self.history_checker = AsyncMock(spec=UnitalkService)
        self.manager_auth.get_by_telegram_id.return_value = _make_manager()
        self.manager_role.get_active_by_role.return_value = [_make_manager()]
        self.batch_service.calc_start_position.return_value = 0
        self.result_store.consume_results.return_value = {}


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


def _fsm_key() -> StorageKey:
    """Build FSM storage key for the default test user in private chat."""
    return StorageKey(
        bot_id=_MOCK_BOT_ID,
        chat_id=DEFAULT_USER_ID,
        user_id=DEFAULT_USER_ID,
        destiny="default",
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
    setup_dialogs(dp)
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


class TestStartHandler:
    @pytest.mark.asyncio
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
            assert "/start" in last.text
            bot.assert_last_bot_message_has_button("Понятно")

    @pytest.mark.asyncio
    async def test_onboarding_to_batch_list(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
            _make_contact(2, "+79002222222", "Maria"),
        ]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    @pytest.mark.asyncio
    async def test_start_shows_empty_when_no_contacts(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        from call_bot.errors import BatchExhaustedError

        holder.batch_service.get_batch.side_effect = BatchExhaustedError()

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Нет контактов" in last.text


class TestStartCallProtection:
    """Active call < 120s blocks /start, >= 120s proceeds."""

    @pytest.mark.asyncio
    async def test_start_blocked_during_active_call(
        self,
        dp: Dispatcher,
        storage: MemoryStorage,
        holder: MockHolder,
    ) -> None:
        """/start with active call < 120s -> 'wait for result' reply."""
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
        ]

        # Pre-set call_initiated_at in FSM (recent call, < 120s ago)
        await storage.set_data(
            key=_fsm_key(),
            data={"call_initiated_at": time.time()},
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Дождитесь результата звонка" in last.text

            # batch_service NOT called — dialog not started
            holder.batch_service.get_batch.assert_not_called()

    @pytest.mark.asyncio
    async def test_start_proceeds_after_timeout(
        self,
        dp: Dispatcher,
        storage: MemoryStorage,
        holder: MockHolder,
    ) -> None:
        """/start with expired call (>= 120s) -> onboarding -> batch list."""
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
        ]

        # Pre-set call_initiated_at in FSM (expired, > 120s ago)
        await storage.set_data(
            key=_fsm_key(),
            data={"call_initiated_at": time.time() - _START_BLOCK_TIMEOUT - 1},
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            # First sees onboarding
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "/start" in last.text

            await bot.click_button_by_text("Понятно")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    @pytest.mark.asyncio
    async def test_start_clears_expired_call(
        self,
        dp: Dispatcher,
        storage: MemoryStorage,
        holder: MockHolder,
    ) -> None:
        """Expired call_initiated_at gets cleared from FSM after /start."""
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
        ]

        await storage.set_data(
            key=_fsm_key(),
            data={"call_initiated_at": time.time() - _START_BLOCK_TIMEOUT - 1},
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

        fsm_data = await storage.get_data(key=_fsm_key())
        assert fsm_data.get("call_initiated_at") is None

    @pytest.mark.asyncio
    async def test_start_without_active_call_shows_onboarding(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start without call_initiated_at -> onboarding."""
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "/start" in last.text
            bot.assert_last_bot_message_has_button("Понятно")


class TestStartBatchPersistence:
    """Batch is saved/restored across /start (RESET_STACK)."""

    @pytest.mark.asyncio
    async def test_batch_preserved_across_start(
        self,
        dp: Dispatcher,
        storage: MemoryStorage,
        holder: MockHolder,
    ) -> None:
        """First /start loads batch, second /start restores it."""
        contacts = [
            _make_contact(1, "+79001111111", "Anna"),
            _make_contact(2, "+79002222222", "Maria"),
        ]
        holder.batch_service.get_batch.return_value = contacts

        async with MockTelegramBot(dp) as bot:
            # First /start — onboarding then batch list
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "(0/2" in last.text

            # Second /start — should restore batch, NOT call service again
            holder.batch_service.get_batch.reset_mock()
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text
            # Batch restored from FSM, no new fetch needed
            holder.batch_service.get_batch.assert_not_called()

    @pytest.mark.asyncio
    async def test_saved_batch_from_fsm_restored(
        self,
        dp: Dispatcher,
        storage: MemoryStorage,
        holder: MockHolder,
    ) -> None:
        """Pre-saved batch in FSM is restored on /start (simulates crash recovery)."""
        saved_batch = [
            {"contact_id": 1, "unitalk_state": "reached"},
            {"contact_id": 2, "unitalk_state": None},
        ]
        await storage.set_data(
            key=_fsm_key(),
            data={
                "saved_batch": saved_batch,
                "saved_last_contact_id": 2,
                "saved_sip_line": "10001",
            },
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Should show restored batch with 1 processed out of 2
            assert "(1/2" in last.text
            # No batch fetch needed
            holder.batch_service.get_batch.assert_not_called()

    @pytest.mark.asyncio
    async def test_saved_batch_cleared_after_restore(
        self,
        dp: Dispatcher,
        storage: MemoryStorage,
        holder: MockHolder,
    ) -> None:
        """After restoring saved batch, FSM saved_ keys are cleared."""
        saved_batch = [
            {"contact_id": 1, "unitalk_state": None},
        ]
        await storage.set_data(
            key=_fsm_key(),
            data={
                "saved_batch": saved_batch,
                "saved_last_contact_id": 1,
                "saved_sip_line": "10001",
            },
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

        fsm_data = await storage.get_data(key=_fsm_key())
        assert fsm_data.get("saved_batch") is None
        assert fsm_data.get("saved_last_contact_id") is None
        assert fsm_data.get("saved_sip_line") is None
