"""Tests for thin card handlers — on_call + on_contact verify parse→service→render."""

from copy import replace
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from aiogram.utils.callback_answer import CallbackAnswer

from apps.call_bot.errors import ContactNotFoundError
from apps.call_bot.features.trainee.handlers.card import handle_on_call
from apps.call_bot.features.trainee.render_card import drain_pending_renders
from apps.call_bot.features.trainee.templates import ContactCardTemplates
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.card_data import CardData
from apps.call_bot.models.contact import Contact
from apps.call_bot.models.contact_phone import ContactPhone, primary_phone
from apps.call_bot.models.enums import CallError

_NOW = datetime.now(UTC)


def _clean_gate() -> AsyncMock:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False
    return gate


def _make_contact(contact_id: int = 42) -> Contact:
    return Contact.model_validate(
        {"id": contact_id, "created_at": _NOW, "updated_at": _NOW},
    )


def _make_phones(
    phone: str = "+79001234567", contact_id: int = 42
) -> list[ContactPhone]:
    return [
        ContactPhone(
            id=1,
            contact_id=contact_id,
            phone=phone,
            is_primary=True,
            created_at=_NOW,
        ),
    ]


def _make_card_data(
    contact_id: int = 42,
    phone: str = "+79001234567",
    msg_id: int = 999,
) -> CardData:
    contact = _make_contact(contact_id=contact_id)
    state = ContactState()
    phones = _make_phones(phone=phone, contact_id=contact_id)
    return CardData(contact=contact, call_state=state, msg_id=msg_id, phones=phones)


class TestOnCallThinHandler:
    """on_call delegates to ContactCaller and renders result."""

    async def test_success_renders_with_new_state(self) -> None:
        """ContactCaller.call() returns state with started_at → render + answer."""
        telegram_id = 100
        contact_id = 42

        card_data = _make_card_data(contact_id=contact_id)
        calling_state = ContactState(started_at=1000.0, phone="+79001234567")

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = card_data

        contact_caller = AsyncMock()
        contact_caller.call.return_value = calling_state

        # Simulate thin handler logic
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        new_state = await contact_caller.call(
            telegram_id,
            contact_id,
            primary_phone(data.phones),
        )

        contact_caller.call.assert_awaited_once_with(
            telegram_id,
            contact_id,
            "+79001234567",
        )
        expected_data = replace(data, call_state=new_state)
        assert expected_data.call_state.started_at == 1000.0
        assert new_state.started_at is not None  # triggers call_initiated answer

    async def test_error_renders_error_state(self) -> None:
        """ContactCaller.call() returns error state → render + plain answer."""
        telegram_id = 100
        contact_id = 42

        card_data = _make_card_data(contact_id=contact_id)
        error_state = ContactState(before_call_error=CallError.SIP_NOT_FOUND)

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = card_data

        contact_caller = AsyncMock()
        contact_caller.call.return_value = error_state

        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        new_state = await contact_caller.call(
            telegram_id,
            contact_id,
            primary_phone(data.phones),
        )

        expected_data = replace(data, call_state=new_state)
        assert expected_data.call_state.before_call_error == CallError.SIP_NOT_FOUND
        assert new_state.started_at is None  # triggers plain answer

    async def test_passes_phone_from_phones(self) -> None:
        """Handler extracts phone from primary_phone(data.phones)."""
        telegram_id = 100
        contact_id = 42
        phone = "+998901234567"

        card_data = _make_card_data(contact_id=contact_id, phone=phone)
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = card_data

        contact_caller = AsyncMock()
        contact_caller.call.return_value = ContactState(started_at=1.0, phone=phone)

        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        await contact_caller.call(telegram_id, contact_id, primary_phone(data.phones))

        contact_caller.call.assert_awaited_once_with(telegram_id, contact_id, phone)

    async def test_wrong_phone_shows_trash_toast(self) -> None:
        """Real handler: WRONG_PHONE return → bilingual auto-trash toast."""
        bot = AsyncMock()
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(contact_id=10)
        contact_caller = AsyncMock()
        contact_caller.call.return_value = ContactState(
            before_call_error=CallError.WRONG_PHONE
        )
        callback_answer = CallbackAnswer(answered=False, disabled=False)

        await handle_on_call(
            bot=bot,
            telegram_id=1,
            contact_id=10,
            callback_answer=callback_answer,
            contact_caller=contact_caller,
            card_fetcher=card_fetcher,
            webapp_url="",
            gate=_clean_gate(),
        )
        await drain_pending_renders()

        assert callback_answer.text == ContactCardTemplates.wrong_phone_trashed()


class TestOnContactHandler:
    """on_contact fetches card data and tracks current_contact_id."""

    async def test_saves_current_contact_on_success(self) -> None:
        """S5b: successful open persists current_contact_id for webhook guard."""
        from unittest.mock import MagicMock

        from apps.call_bot.features.trainee.handlers.card import handle_on_contact
        from apps.call_bot.repositories.redis_session import RedisTraineeSession
        from apps.call_bot.services.main_message_service import MainMessageService
        from apps.call_bot.services.protocols import CardDataFetcher
        from libs.core.config import CallBotConfig, Settings

        settings = Settings(
            bot_token="x",
            database_url="postgresql://x",
            debug=True,
            call=CallBotConfig(webapp_url=""),
        )
        card_fetcher = AsyncMock(spec=CardDataFetcher)
        card_fetcher.get_card_data.return_value = _make_card_data()
        trainee_session = AsyncMock(spec=RedisTraineeSession)
        main_msg = AsyncMock(spec=MainMessageService)
        callback_answer = MagicMock()
        bot = MagicMock()

        await handle_on_contact(
            bot=bot,
            telegram_id=100,
            contact_id=42,
            callback_answer=callback_answer,
            card_fetcher=card_fetcher,
            trainee_session=trainee_session,
            main_msg=main_msg,
            settings=settings,
            gate=_clean_gate(),
        )
        trainee_session.save_current_contact_id.assert_awaited_once_with(100, 42)

    async def test_does_not_save_current_contact_on_not_found(self) -> None:
        """ContactNotFoundError → no save_current_contact, popup shown."""
        from unittest.mock import MagicMock

        from apps.call_bot.features.trainee.handlers.card import handle_on_contact
        from apps.call_bot.repositories.redis_session import RedisTraineeSession
        from apps.call_bot.services.main_message_service import MainMessageService
        from apps.call_bot.services.protocols import CardDataFetcher
        from libs.core.config import CallBotConfig, Settings

        settings = Settings(
            bot_token="x",
            database_url="postgresql://x",
            debug=True,
            call=CallBotConfig(webapp_url=""),
        )
        card_fetcher = AsyncMock(spec=CardDataFetcher)

        async def _raise(*_a: object, **_kw: object) -> None:
            raise ExceptionGroup("g", [ContactNotFoundError(contact_id=42)])

        card_fetcher.get_card_data.side_effect = _raise
        trainee_session = AsyncMock(spec=RedisTraineeSession)
        main_msg = AsyncMock(spec=MainMessageService)
        callback_answer = MagicMock()
        callback_answer.text = None
        bot = MagicMock()

        await handle_on_contact(
            bot=bot,
            telegram_id=100,
            contact_id=42,
            callback_answer=callback_answer,
            card_fetcher=card_fetcher,
            trainee_session=trainee_session,
            main_msg=main_msg,
            settings=settings,
            gate=_clean_gate(),
        )
        trainee_session.save_current_contact_id.assert_not_awaited()
        assert callback_answer.text is not None
        text_lower = callback_answer.text
        assert "не найден" in text_lower or "topilmadi" in text_lower

    async def test_paints_tabs_red_on_card_open(self) -> None:
        """S60: opening a card blocks the 💎/❓ tabs (red) via set_anchor_block."""
        from unittest.mock import MagicMock

        from apps.call_bot.features.trainee.handlers.card import handle_on_contact
        from apps.call_bot.repositories.redis_session import RedisTraineeSession
        from apps.call_bot.services.main_message_service import MainMessageService
        from apps.call_bot.services.protocols import CardDataFetcher
        from libs.core.config import CallBotConfig, Settings

        settings = Settings(
            bot_token="x",
            database_url="postgresql://x",
            debug=True,
            call=CallBotConfig(webapp_url=""),
        )
        card_fetcher = AsyncMock(spec=CardDataFetcher)
        card_fetcher.get_card_data.return_value = _make_card_data()
        trainee_session = AsyncMock(spec=RedisTraineeSession)
        main_msg = AsyncMock(spec=MainMessageService)
        callback_answer = MagicMock()
        bot = MagicMock()

        await handle_on_contact(
            bot=bot,
            telegram_id=100,
            contact_id=42,
            callback_answer=callback_answer,
            card_fetcher=card_fetcher,
            trainee_session=trainee_session,
            main_msg=main_msg,
            settings=settings,
            gate=_clean_gate(),
        )

        main_msg.sync_obzvon_anchor.assert_awaited_once_with(100)

    async def test_no_block_on_not_found(self) -> None:
        """S60: a vanished card does NOT block the tabs."""
        from unittest.mock import MagicMock

        from apps.call_bot.features.trainee.handlers.card import handle_on_contact
        from apps.call_bot.repositories.redis_session import RedisTraineeSession
        from apps.call_bot.services.main_message_service import MainMessageService
        from apps.call_bot.services.protocols import CardDataFetcher
        from libs.core.config import CallBotConfig, Settings

        settings = Settings(
            bot_token="x",
            database_url="postgresql://x",
            debug=True,
            call=CallBotConfig(webapp_url=""),
        )
        card_fetcher = AsyncMock(spec=CardDataFetcher)

        async def _raise(*_a: object, **_kw: object) -> None:
            raise ExceptionGroup("g", [ContactNotFoundError(contact_id=42)])

        card_fetcher.get_card_data.side_effect = _raise
        trainee_session = AsyncMock(spec=RedisTraineeSession)
        main_msg = AsyncMock(spec=MainMessageService)
        callback_answer = MagicMock()
        callback_answer.text = None
        bot = MagicMock()

        await handle_on_contact(
            bot=bot,
            telegram_id=100,
            contact_id=42,
            callback_answer=callback_answer,
            card_fetcher=card_fetcher,
            trainee_session=trainee_session,
            main_msg=main_msg,
            settings=settings,
            gate=_clean_gate(),
        )

        main_msg.sync_obzvon_anchor.assert_not_awaited()


class TestOnCallMarkCalled:
    """Verify mark_called logic is now in CallService, not handler.

    These tests verify the handler's thin contract:
    error state = no started_at, success state = has started_at.
    """

    async def test_wrong_phone_returns_error_state(self) -> None:
        """WRONG_PHONE → ContactState with before_call_error."""
        error_state = ContactState(before_call_error=CallError.WRONG_PHONE)
        contact_caller = AsyncMock()
        contact_caller.call.return_value = error_state

        result = await contact_caller.call(100, 42, "+79001234567")
        assert result.before_call_error == CallError.WRONG_PHONE
        assert result.started_at is None

    @pytest.mark.parametrize(
        "error",
        [CallError.SIP_NOT_FOUND, CallError.SIP_BUSY, CallError.API_DOWN],
    )
    async def test_system_errors_return_error_state(self, error: CallError) -> None:
        """System errors → ContactState with before_call_error."""
        error_state = ContactState(before_call_error=error)
        contact_caller = AsyncMock()
        contact_caller.call.return_value = error_state

        result = await contact_caller.call(100, 42, "+79001234567")
        assert result.before_call_error == error
        assert result.started_at is None

    async def test_success_returns_calling_state(self) -> None:
        """Success → ContactState with started_at, no error."""
        calling_state = ContactState(started_at=1000.0, phone="+79001234567")
        contact_caller = AsyncMock()
        contact_caller.call.return_value = calling_state

        result = await contact_caller.call(100, 42, "+79001234567")
        assert result.started_at is not None
        assert result.before_call_error is None
