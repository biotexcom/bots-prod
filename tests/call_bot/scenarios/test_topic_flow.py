"""Scenario tests — full topic feature flows with MockTelegramBot."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.errors import ImportValidationError
from call_bot.features.topic import setup as setup_topic
from call_bot.models.import_result import ImportResult
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import CsvImporter, PassportRecognizer
from libs.config import Settings, get_settings
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerBulkWriter,
    ManagerListReader,
)
from tests.mock_server import MockTelegramBot

# Use real settings from .env.test for middleware chat_id/thread_id matching
_settings = get_settings()
OWNER_GROUP_ID = _settings.call.topic_group_id
OWNER_THREAD_ID = _settings.call.topic_thread_id
OWNER_TG_ID = 123456789  # Default MockTelegramBot user_id


def _make_owner() -> Manager:
    return Manager(
        id=1,
        telegram_id=OWNER_TG_ID,
        pseudonym="Owner",
        real_name=None,
        role=ManagerRole.OWNER,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _make_trainee(
    manager_id: int = 2,
    telegram_id: int = 7172139170,
    pseudonym: str = "Trainee",
    is_active: bool = True,
) -> Manager:
    return Manager(
        id=manager_id,
        telegram_id=telegram_id,
        pseudonym=pseudonym,
        real_name=None,
        role=ManagerRole.TRAINEE,
        is_active=is_active,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class MockHolder:
    def __init__(self, storage: BaseStorage) -> None:
        self.import_service = AsyncMock(spec=ImportService)
        self.manager_auth = AsyncMock(spec=ManagerAuthChecker)
        self.manager_list = AsyncMock(spec=ManagerListReader)
        self.manager_writer = AsyncMock(spec=ManagerActiveWriter)
        self.manager_bulk_writer = AsyncMock(spec=ManagerBulkWriter)
        self.ocr = AsyncMock(spec=PassportRecognizer)
        self.trainee_session = AsyncMock(spec=RedisTraineeSession)
        self.call_state = AsyncMock(spec=RedisCallState)
        self.settings = get_settings()
        self.storage = storage

        # Default: owner recognized, others not
        self.manager_auth.get_by_telegram_id.side_effect = self._auth_lookup

    def _auth_lookup(self, tid: int) -> Manager | None:
        if tid == OWNER_TG_ID:
            return _make_owner()
        return None


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def import_service(self) -> AnyOf[ImportService, CsvImporter]:
        return self._holder.import_service

    @provide
    def manager_auth(self) -> ManagerAuthChecker:
        return self._holder.manager_auth

    @provide
    def manager_list(self) -> ManagerListReader:
        return self._holder.manager_list

    @provide
    def manager_writer(self) -> ManagerActiveWriter:
        return self._holder.manager_writer

    @provide
    def manager_bulk_writer(self) -> ManagerBulkWriter:
        return self._holder.manager_bulk_writer

    @provide
    def ocr(self) -> PassportRecognizer:
        return self._holder.ocr

    @provide
    def trainee_session(self) -> RedisTraineeSession:
        return self._holder.trainee_session

    @provide
    def call_state(self) -> RedisCallState:
        return self._holder.call_state

    @provide
    def settings(self) -> Settings:
        return self._holder.settings


class _StorageProvider(Provider):
    scope = Scope.APP

    def __init__(self, storage: BaseStorage) -> None:
        super().__init__()
        self._storage = storage

    @provide
    def storage(self) -> BaseStorage:
        return self._storage


def _bot_kwargs() -> dict[str, Any]:
    """Common kwargs for MockTelegramBot targeting the owner topic."""
    return {
        "chat_id": OWNER_GROUP_ID,
        "chat_type": "supergroup",
        "message_thread_id": OWNER_THREAD_ID,
        "user_id": OWNER_TG_ID,
    }


@pytest.fixture
def storage() -> MemoryStorage:
    return MemoryStorage()


@pytest.fixture
def holder(storage: MemoryStorage) -> MockHolder:
    return MockHolder(storage)


@pytest_asyncio.fixture
async def dp(holder: MockHolder, storage: MemoryStorage) -> AsyncIterator[Dispatcher]:
    dp = Dispatcher(storage=storage)
    dp.include_router(setup_topic())
    container = make_async_container(
        _MockProvider(holder),
        _StorageProvider(storage),
    )
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


class TestTopicUploadFlow:
    """Upload CSV — full multi-step flow."""

    async def test_upload_csv_success(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Click upload -> send CSV -> import result shown."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        holder.import_service.import_csv.return_value = ImportResult(
            total=50, imported=45, skipped=5
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            # Step 1: click upload button
            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "CSV" in last.text

            # Step 2: send CSV file
            await bot.send_document(file_name="contacts.csv", mime_type="text/csv")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "45" in last.text

    async def test_upload_non_csv_then_csv(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Non-CSV file -> error -> valid CSV -> success."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        holder.import_service.import_csv.return_value = ImportResult(
            total=10, imported=10, skipped=0
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )

            # Step 2: send wrong file type
            await bot.send_document(
                file_name="report.xlsx",
                mime_type="application/xlsx",
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "csv" in last.text.lower()

            # Step 3: send correct CSV
            await bot.send_document(file_name="contacts.csv", mime_type="text/csv")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "10" in last.text

    async def test_upload_csv_validation_error(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """CSV with bad data -> ImportValidationError -> error shown."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        holder.import_service.import_csv.side_effect = ImportValidationError(
            "Column 'phone' is missing"
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )
            await bot.send_document(file_name="bad.csv", mime_type="text/csv")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "phone" in last.text.lower()

    async def test_non_document_message_in_upload_state(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Text message during upload state -> reminder to send CSV."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )

            # Send text instead of file
            await bot.send_message("just some text")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "CSV" in last.text


class TestTopicClearFlow:
    """Clear button deletes tracked messages."""

    async def test_upload_then_clear(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Upload CSV -> clear -> tracked messages deleted."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        holder.import_service.import_csv.return_value = ImportResult(
            total=10, imported=10, skipped=0
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            # Upload CSV to create tracked messages
            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )
            await bot.send_document(file_name="contacts.csv", mime_type="text/csv")

            # Verify messages exist
            bot_messages = bot.get_bot_messages()
            assert len(bot_messages) >= 2  # prompt + result

            # Click clear
            await bot.click_button(
                TopicMenuCallback(action="clear").pack(), message_id=1
            )

            # Callback answered with popup
            answers = bot.get_callback_answers()
            assert any("Сообщения удалены" in a.data.get("text", "") for a in answers)


class TestTopicAddManagerFlow:
    """Add manager — full multi-step flow."""

    async def test_add_manager_success(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Click add_manager -> enter valid ID -> asks for passport photo."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            # Step 1: click add_manager
            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(), message_id=1
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None

            # Step 2: enter trainee Telegram ID
            await bot.send_message("7172139170")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "фото" in last.text.lower()

    async def test_add_manager_invalid_then_valid(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Invalid ID -> error -> valid ID -> asks for passport photo."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(), message_id=1
            )

            # Step 2: invalid format
            await bot.send_message("not_a_number")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None

            # Step 3: valid ID (no more DB lookup step)
            await bot.send_message("555")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "фото" in last.text.lower()


class TestTopicManagerListFlow:
    """Manager list — view, detail, activate/deactivate."""

    async def test_view_manager_list(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Click managers -> list shown with trainee names."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        managers = [
            _make_trainee(manager_id=2, pseudonym="Alice"),
            _make_trainee(manager_id=3, pseudonym="Bob"),
        ]
        holder.manager_list.get_all.return_value = managers

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="managers").pack(), message_id=1
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Alice" in last.text
            assert "Bob" in last.text

    async def test_manager_list_then_detail(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Managers -> click manager -> card shown."""
        from call_bot.features.topic.callbacks import (
            TopicMenuCallback,
        )

        trainee = _make_trainee(manager_id=2, pseudonym="Alice")
        holder.manager_list.get_all.return_value = [trainee]
        holder.manager_list.get_by_id.return_value = trainee

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            # Step 1: open manager list
            await bot.click_button(
                TopicMenuCallback(action="managers").pack(), message_id=1
            )
            list_msg = bot.get_last_bot_message()
            assert list_msg is not None
            assert "Alice" in (list_msg.text or "")

            # Step 2: click on manager -> detail card
            await bot.click_button_by_text("Alice")

            card = bot.get_last_bot_message()
            assert card is not None
            assert card.text is not None
            assert "Alice" in card.text

    async def test_deactivate_manager_from_detail(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Managers -> detail -> deactivate -> popup + list refreshed."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        trainee = _make_trainee(manager_id=2, pseudonym="Alice")
        deactivated = _make_trainee(manager_id=2, pseudonym="Alice", is_active=False)
        holder.manager_list.get_all.return_value = [trainee]
        holder.manager_list.get_by_id.return_value = trainee
        holder.manager_writer.update_active.return_value = deactivated

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            # Open list
            await bot.click_button(
                TopicMenuCallback(action="managers").pack(), message_id=1
            )
            # Open detail
            await bot.click_button_by_text("Alice")

            # Click deactivate
            await bot.click_button_by_text("Деактивировать")

            # Manager writer called with is_active=False
            holder.manager_writer.update_active.assert_called_once_with(
                2, is_active=False
            )

            # Popup shown
            answers = bot.get_callback_answers()
            assert any(
                "деактивирован" in a.data.get("text", "").lower() for a in answers
            )

    async def test_activate_manager_from_detail(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Managers -> detail (inactive) -> activate -> popup."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        trainee = _make_trainee(manager_id=2, pseudonym="Bob", is_active=False)
        activated = _make_trainee(manager_id=2, pseudonym="Bob", is_active=True)
        holder.manager_list.get_all.return_value = [trainee]
        holder.manager_list.get_by_id.return_value = trainee
        holder.manager_writer.update_active.return_value = activated

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="managers").pack(), message_id=1
            )
            await bot.click_button_by_text("Bob")

            # Click activate
            await bot.click_button_by_text("Активировать")

            holder.manager_writer.update_active.assert_called_once_with(
                2, is_active=True
            )

            answers = bot.get_callback_answers()
            assert any("активирован" in a.data.get("text", "").lower() for a in answers)

    async def test_empty_manager_list(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Click managers with empty list -> 'empty' shown."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        holder.manager_list.get_all.return_value = []

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="managers").pack(), message_id=1
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Empty list text
            assert "пуст" in last.text.lower()


class TestTopicAccessDenied:
    """Access middleware blocks non-owners."""

    async def test_non_owner_message_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Non-owner sends message in topic -> 'no access' reply."""
        non_owner_id = 999888777

        async with MockTelegramBot(
            dp,
            chat_id=OWNER_GROUP_ID,
            chat_type="supergroup",
            message_thread_id=OWNER_THREAD_ID,
            user_id=non_owner_id,
        ) as bot:
            await bot.send_message("hello")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "нет доступа" in last.text.lower()

    async def test_non_owner_callback_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Non-owner clicks button -> popup alert."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        non_owner_id = 999888777

        async with MockTelegramBot(
            dp,
            chat_id=OWNER_GROUP_ID,
            chat_type="supergroup",
            message_thread_id=OWNER_THREAD_ID,
            user_id=non_owner_id,
        ) as bot:
            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )

            answers = bot.get_callback_answers()
            assert any("доступа" in a.data.get("text", "").lower() for a in answers)


class TestTopicContentFilterFlow:
    """Content filter — blocks wrong content type in FSM states."""

    async def test_photo_blocked_in_waiting_manager_id(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Send photo while waiting for text ID -> blocked by middleware."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            # Enter add_manager flow
            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(),
                message_id=1,
            )
            # Send photo instead of text ID
            await bot.send_photo(file_id="fake_photo_id")
            messages = bot.get_bot_messages()
            # Should get blocked — last message should be
            # "send text" error, not passport prompt
            texts = [m.text for m in messages if m.text]
            assert not any("фото паспорта" in t.lower() for t in texts)

    async def test_random_message_without_fsm_state_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Owner sends random text without FSM state -> blocked."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.send_message("random text here")
            messages = bot.get_bot_messages()
            # Should be blocked by content filter default msg
            texts = [m.text for m in messages if m.text]
            assert any("кнопк" in t.lower() for t in texts)


class TestTopicAddTraineeFullFlow:
    """Add trainee — full 4-step flow with mocked OCR."""

    async def test_full_flow_id_to_pseudonym(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """ID -> passport photo -> pseudonym prompt (OCR mocked)."""
        from call_bot.features.topic.callbacks import TopicMenuCallback
        from call_bot.models.ocr import CallPassportResult

        holder.ocr.recognize.return_value = CallPassportResult(
            last_name="Ivanov",
            first_name="Ivan",
            middle_name="Ivanovich",
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            # Step 1: click add_manager
            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(),
                message_id=1,
            )

            # Step 2: enter ID
            await bot.send_message("123456789")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "фото" in last.text.lower()

            # Step 3: send passport photo
            await bot.send_photo(file_id="fake_passport")
            messages = bot.get_bot_messages()
            texts = [m.text for m in messages if m.text]
            # Should see recognized name + pseudonym prompt
            assert any("Ivanov" in t for t in texts)
            assert any("псевдоним" in t.lower() for t in texts)

    async def test_pseudonym_validation_too_short(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Pseudonym too short -> error, can retry."""
        from call_bot.features.topic.callbacks import TopicMenuCallback
        from call_bot.models.ocr import CallPassportResult

        holder.ocr.recognize.return_value = CallPassportResult(
            last_name="Ivanov",
            first_name="Ivan",
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(),
                message_id=1,
            )
            await bot.send_message("555")
            await bot.send_photo(file_id="fake_passport")

            # Enter too-short pseudonym
            await bot.send_message("AB")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Should show validation error
            assert "3" in last.text  # min length mentioned

            # Retry with valid pseudonym
            await bot.send_message("Alice")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "email" in last.text.lower()

    async def test_full_flow_to_completion(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Full flow: ID -> photo -> pseudonym -> email -> password -> SIP."""
        from call_bot.features.topic.callbacks import TopicMenuCallback
        from call_bot.models.ocr import CallPassportResult

        holder.ocr.recognize.return_value = CallPassportResult(
            last_name="Ivanov",
            first_name="Ivan",
            middle_name="Ivanovich",
        )
        holder.manager_bulk_writer.upsert.return_value = None

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            # Step 1: click add_manager
            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(),
                message_id=1,
            )

            # Step 2: enter ID
            await bot.send_message("999888777")

            # Step 3: send passport photo
            await bot.send_photo(file_id="fake_passport")

            # Step 4: enter pseudonym
            await bot.send_message("Alice")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "email" in last.text.lower()

            # Step 5: enter email
            await bot.send_message("alice@example.com")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Should show "ask password" prompt
            assert "парол" in last.text.lower() or "parol" in last.text.lower()

            # Step 6: enter password
            await bot.send_message("secret123")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Should show "ask SIP" prompt
            assert "sip" in last.text.lower()

            # Step 7: enter SIP line
            await bot.send_message("11203")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Should show "saved" message
            assert "сохран" in last.text.lower() or "saqlandi" in last.text.lower()

            # Verify upsert was called with password and sip_line
            holder.manager_bulk_writer.upsert.assert_awaited_once()
            call_kwargs = holder.manager_bulk_writer.upsert.call_args
            assert call_kwargs is not None
            upsert_data = call_kwargs[0][0]
            assert upsert_data["unitalk_password"] == "secret123"
            assert upsert_data["sip_line"] == "11203"

    async def test_invalid_email_then_valid(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Invalid email -> error -> valid email -> password -> SIP -> saved."""
        from call_bot.features.topic.callbacks import TopicMenuCallback
        from call_bot.models.ocr import CallPassportResult

        holder.ocr.recognize.return_value = CallPassportResult(
            last_name="Ivanov",
            first_name="Ivan",
        )
        holder.manager_bulk_writer.upsert.return_value = None

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(),
                message_id=1,
            )
            await bot.send_message("555")
            await bot.send_photo(file_id="fake_passport")
            await bot.send_message("Alice")

            # Enter invalid email
            await bot.send_message("not-an-email")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "email" in last.text.lower()

            # Enter valid email
            await bot.send_message("alice@example.com")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Should show "ask password" prompt
            assert "парол" in last.text.lower() or "parol" in last.text.lower()

            # Enter password
            await bot.send_message("mypass123")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "sip" in last.text.lower()

            # Enter SIP line
            await bot.send_message("10884")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "сохран" in last.text.lower() or "saqlandi" in last.text.lower()

            holder.manager_bulk_writer.upsert.assert_awaited_once()

    async def test_ocr_extraction_error_allows_retry(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """OcrExtractionError -> 'unreadable' message -> retry with another photo."""
        from call_bot.features.topic.callbacks import TopicMenuCallback
        from call_bot.models.ocr import CallPassportResult
        from libs.ocr.errors import OcrExtractionError

        call_count = 0

        async def _ocr_side_effect(*args: Any, **kwargs: Any) -> CallPassportResult:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise OcrExtractionError("Cannot parse")
            return CallPassportResult(last_name="Ivanov", first_name="Ivan")

        holder.ocr.recognize.side_effect = _ocr_side_effect

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(),
                message_id=1,
            )
            await bot.send_message("555")

            # First photo — OCR fails
            await bot.send_photo(file_id="bad_photo")
            messages = bot.get_bot_messages()
            texts = [m.text for m in messages if m.text]
            assert any(
                "распознать" in t.lower() or "aniqlab" in t.lower() for t in texts
            )

            # Retry with better photo — OCR succeeds
            await bot.send_photo(file_id="good_photo")
            messages = bot.get_bot_messages()
            texts = [m.text for m in messages if m.text]
            assert any("Ivanov" in t for t in texts)
            assert any("псевдоним" in t.lower() for t in texts)

    async def test_non_image_document_rejected_in_passport_step(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Non-image document in passport step -> rejected with error."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(),
                message_id=1,
            )
            await bot.send_message("555")

            # Send PDF instead of image
            await bot.send_document(
                file_name="resume.pdf",
                mime_type="application/pdf",
            )

            messages = bot.get_bot_messages()
            texts = [m.text for m in messages if m.text]
            # Should reject non-image — either "фото" or "image" or similar
            assert not any("псевдоним" in t.lower() for t in texts)

    async def test_image_document_accepted_in_passport_step(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Image document (not compressed photo) in passport step -> accepted."""
        from call_bot.features.topic.callbacks import TopicMenuCallback
        from call_bot.models.ocr import CallPassportResult

        holder.ocr.recognize.return_value = CallPassportResult(
            last_name="Petrov",
            first_name="Petr",
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(),
                message_id=1,
            )
            await bot.send_message("555")

            # Send image as document (uncompressed)
            await bot.send_document(
                file_name="passport.jpg",
                mime_type="image/jpeg",
            )

            messages = bot.get_bot_messages()
            texts = [m.text for m in messages if m.text]
            assert any("Petrov" in t for t in texts)
            assert any("псевдоним" in t.lower() for t in texts)


class TestTopicPhase33Hardening:
    """E2E tests for Phase 33 hardening features."""

    async def test_upload_csv_too_large_rejected(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """CSV > 1MB -> rejected before download."""
        from call_bot.features.topic.callbacks import TopicMenuCallback

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )

            # Send 2MB CSV
            await bot.send_document(
                file_name="huge.csv",
                mime_type="text/csv",
                file_size=2_097_152,
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "1 МБ" in last.text or "1 MB" in last.text

            # Import service was NOT called
            holder.import_service.import_csv.assert_not_awaited()

    async def test_pseudonym_emoji_rejected(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Pseudonym with emoji -> rejected, can retry with valid."""
        from call_bot.features.topic.callbacks import TopicMenuCallback
        from call_bot.models.ocr import CallPassportResult

        holder.ocr.recognize.return_value = CallPassportResult(
            last_name="Ivanov", first_name="Ivan"
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(),
                message_id=1,
            )
            await bot.send_message("555")
            await bot.send_photo(file_id="fake_passport")

            # Enter pseudonym with emoji — should be rejected
            await bot.send_message("Hello 😀")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "3-50" in last.text

            # Retry with valid pseudonym
            await bot.send_message("Ivan")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "email" in last.text.lower()
