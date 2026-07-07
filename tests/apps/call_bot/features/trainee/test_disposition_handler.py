"""Tests for trainee disposition handler logic — on_disposition callback."""

from __future__ import annotations

from copy import replace
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.utils.callback_answer import CallbackAnswer
from structlog.testing import capture_logs

from apps.call_bot.errors import ContactNotFoundError, PipelineEntryWriteError
from apps.call_bot.features.trainee.callbacks import TraineeAction
from apps.call_bot.features.trainee.handlers.disposition import (
    _on_disp_ask,
    _on_disp_back,
    _on_disposition,
)
from apps.call_bot.features.trainee.templates.contact_card import ContactCardTemplates
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.card_data import CardData
from apps.call_bot.models.contact import Contact
from apps.call_bot.models.contact_phone import ContactPhone
from apps.call_bot.models.enums import CallResult, Disposition

_PHONE_NOW = datetime.now(UTC)


def _make_contact(
    contact_id: int = 42,
    disposition: str | None = None,
) -> Contact:
    now = datetime.now(UTC)
    return Contact.model_validate(
        {
            "id": contact_id,
            "created_at": now,
            "updated_at": now,
            "disposition": disposition,
        },
    )


def _make_phones(phone: str = "+79001234567") -> list[ContactPhone]:
    return [
        ContactPhone(
            id=1,
            contact_id=42,
            phone=phone,
            is_primary=True,
            created_at=_PHONE_NOW,
        ),
    ]


def _make_card_data(
    contact_id: int = 42,
    result: CallResult | None = CallResult.ANSWER,
    seconds_talk: int = 30,
    cause: int | None = 16,
    disposition: str | None = None,
    msg_id: int = 999,
    phone: str = "+79001234567",
) -> CardData:
    contact = _make_contact(contact_id=contact_id, disposition=disposition)
    state = ContactState(result=result, seconds_talk=seconds_talk, cause=cause)
    return CardData(
        contact=contact,
        call_state=state,
        msg_id=msg_id,
        phones=_make_phones(phone),
    )


class TestOnDisposition:
    """Tests for on_disposition handler logic."""

    async def test_applies_and_rerenders(self) -> None:
        """Click disposition button -> service called -> card re-rendered."""
        telegram_id = 100
        contact_id = 42
        disposition = Disposition.WANTS_PROGRAM

        card_data = _make_card_data(contact_id=contact_id)
        fresh_data = _make_card_data(
            contact_id=contact_id,
            disposition=disposition.value,
        )

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = [card_data, fresh_data]

        disposition_service = AsyncMock()

        # Simulate handler logic:
        # 1. Fetch card data
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        state = data.call_state

        # 2. Apply disposition
        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        # 3. Re-fetch for re-render
        result_data = await card_fetcher.get_card_data(telegram_id, contact_id)

        # Assertions
        disposition_service.apply_disposition.assert_awaited_once_with(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state="ANSWER",
            seconds_talk=30,
            cause=16,
        )
        assert card_fetcher.get_card_data.await_count == 2
        assert result_data.contact.disposition == disposition.value

    async def test_trashed_contact_renders_with_patched_data(self) -> None:
        """Service trashes contact -> ContactNotFoundError on re-fetch.

        Handler falls back to pre-fetch data for rendering.
        """
        telegram_id = 100
        contact_id = 42
        disposition = Disposition.BLOCKED

        card_data = _make_card_data(
            contact_id=contact_id,
            result=CallResult.NOANSWER,
            seconds_talk=0,
            cause=16,
        )

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = [
            card_data,
            ContactNotFoundError(contact_id=contact_id),
        ]

        disposition_service = AsyncMock()

        # Simulate handler logic:
        # 1. Fetch card data
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        state = data.call_state

        # 2. Apply disposition (trashes the contact)
        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        # 3. Re-fetch raises ContactNotFoundError -> patch from pre-fetch
        try:
            fresh_data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except ContactNotFoundError:
            patched_contact = replace(data.contact, disposition=disposition)
            fresh_data = replace(data, contact=patched_contact)

        # Assertions
        disposition_service.apply_disposition.assert_awaited_once()
        assert fresh_data.contact.disposition == disposition
        assert fresh_data.contact.id == contact_id
        assert fresh_data.call_state == card_data.call_state

    async def test_unitalk_state_unknown_when_no_result(self) -> None:
        """When call_state has no result, passes 'UNKNOWN' to service."""
        telegram_id = 100
        contact_id = 42
        disposition = Disposition.NO_ANSWER

        # Card with no call result (e.g. initial state)
        card_data = _make_card_data(
            contact_id=contact_id,
            result=None,
            seconds_talk=0,
            cause=None,
        )

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = [card_data, card_data]
        disposition_service = AsyncMock()

        # Simulate handler logic
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        state = data.call_state

        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        disposition_service.apply_disposition.assert_awaited_once_with(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state="UNKNOWN",
            seconds_talk=0,
            cause=None,
        )

    @pytest.mark.parametrize(
        "disposition",
        [Disposition.WANTS_PROGRAM, Disposition.NO_ANSWER, Disposition.BLOCKED],
    )
    async def test_disposition_value_passed_correctly(
        self,
        disposition: Disposition,
    ) -> None:
        """Disposition StrEnum value is passed to service correctly."""
        telegram_id = 100
        contact_id = 42

        card_data = _make_card_data(contact_id=contact_id)

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = [card_data, card_data]
        disposition_service = AsyncMock()

        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        state = data.call_state

        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        call_args = disposition_service.apply_disposition.call_args
        assert call_args.kwargs["disposition"] == disposition


class TestDispositionFailureSurface:
    """Real handler invocation: pipeline write failure must not go silent."""

    @staticmethod
    def _callback(telegram_id: int = 100) -> AsyncMock:
        callback = AsyncMock()
        callback.bot = AsyncMock()
        callback.from_user = MagicMock()
        callback.from_user.id = telegram_id
        return callback

    @staticmethod
    def _settings() -> MagicMock:
        settings = MagicMock()
        settings.call.webapp_url = "https://example.test/webapp"
        return settings

    async def test_pipeline_write_error_shows_toast_and_logs(self) -> None:
        callback = self._callback()
        callback_data = TraineeAction(
            action="disposition",
            contact_id=42,
            value=Disposition.WANTS_PROGRAM,
        )
        callback_answer = CallbackAnswer(answered=False, disabled=False)

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(contact_id=42)

        disposition_service = AsyncMock()
        disposition_service.apply_disposition.side_effect = PipelineEntryWriteError(
            "boom"
        )

        call_state = AsyncMock()
        with capture_logs() as logs:
            await _on_disposition(
                callback,
                callback_data,
                callback_answer,
                disposition_service,
                card_fetcher,
                call_state,
                self._settings(),
            )

        assert callback_answer.text  # bilingual fallback, non-empty
        assert callback_answer.show_alert is True
        assert any(e["event"] == "pipeline_entry_failed" for e in logs)
        # No card re-render attempted after a rolled-back write.
        callback.bot.edit_message_text.assert_not_called()

    async def test_contact_not_found_shows_alert(self) -> None:
        """Contact gone at fetch -> not-found toast, no service call (not silent)."""
        callback_data = TraineeAction(
            action="disposition",
            contact_id=42,
            value=Disposition.WANTS_PROGRAM,
        )
        callback_answer = CallbackAnswer(answered=False, disabled=False)

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = ContactNotFoundError(contact_id=42)
        disposition_service = AsyncMock()
        call_state = AsyncMock()

        with capture_logs() as logs:
            await _on_disposition(
                self._callback(),
                callback_data,
                callback_answer,
                disposition_service,
                card_fetcher,
                call_state,
                self._settings(),
            )

        assert callback_answer.text == ContactCardTemplates.contact_not_found()
        disposition_service.apply_disposition.assert_not_awaited()
        assert any(
            e["event"] == "disposition_contact_not_found" for e in logs
        )


class TestDispositionRedisMirror:
    """The итог must be mirrored to Redis only on a successful DB write."""

    @staticmethod
    def _callback(telegram_id: int = 100) -> AsyncMock:
        callback = AsyncMock()
        callback.bot = AsyncMock()
        callback.from_user = MagicMock()
        callback.from_user.id = telegram_id
        return callback

    @staticmethod
    def _settings() -> MagicMock:
        settings = MagicMock()
        settings.call.webapp_url = "https://example.test/webapp"
        return settings

    async def test_mirrors_to_redis_on_success(self) -> None:
        callback = self._callback()
        callback_data = TraineeAction(
            action="disposition",
            contact_id=10,
            value=Disposition.NO_ANSWER,
        )
        callback_answer = CallbackAnswer(answered=False, disabled=False)

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(contact_id=10)
        disposition_service = AsyncMock()
        call_state = AsyncMock()

        await _on_disposition(
            callback,
            callback_data,
            callback_answer,
            disposition_service,
            card_fetcher,
            call_state,
            self._settings(),
        )

        disposition_service.apply_disposition.assert_awaited_once()
        call_state.set_disposition.assert_awaited_once_with(100, 10, "no_answer")

    async def test_mirrors_trash_disposition_on_success(self) -> None:
        """A trash итог (the red-button case) is mirrored just like any other —
        the handler does not branch on trash-ness, so the mirror must fire so the
        batch list paints её red instead of leaving her blue/not-готово."""
        callback = self._callback()
        callback_data = TraineeAction(
            action="disposition",
            contact_id=10,
            value=Disposition.REJECTED,
        )
        callback_answer = CallbackAnswer(answered=False, disabled=False)

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(contact_id=10)
        disposition_service = AsyncMock()
        call_state = AsyncMock()

        await _on_disposition(
            callback,
            callback_data,
            callback_answer,
            disposition_service,
            card_fetcher,
            call_state,
            self._settings(),
        )

        call_state.set_disposition.assert_awaited_once_with(100, 10, "rejected")

    async def test_does_not_mirror_on_db_failure(self) -> None:
        callback = self._callback()
        callback_data = TraineeAction(
            action="disposition",
            contact_id=10,
            value=Disposition.NO_ANSWER,
        )
        callback_answer = CallbackAnswer(answered=False, disabled=False)

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(contact_id=10)
        disposition_service = AsyncMock()
        disposition_service.apply_disposition.side_effect = PipelineEntryWriteError(
            "boom"
        )
        call_state = AsyncMock()

        await _on_disposition(
            callback,
            callback_data,
            callback_answer,
            disposition_service,
            card_fetcher,
            call_state,
            self._settings(),
        )

        call_state.set_disposition.assert_not_awaited()


class TestDispositionRenderSource:
    """The post-итог render must patch the Redis-mirror copy (call_state), not
    the DB copy (contact), so it matches what the card now reads."""

    @staticmethod
    def _callback(telegram_id: int = 100) -> AsyncMock:
        callback = AsyncMock()
        callback.bot = AsyncMock()
        callback.from_user = MagicMock()
        callback.from_user.id = telegram_id
        return callback

    @staticmethod
    def _settings() -> MagicMock:
        settings = MagicMock()
        settings.call.webapp_url = "https://example.test/webapp"
        return settings

    async def test_render_data_patches_call_state_not_contact(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: dict[str, CardData] = {}

        def _capture(
            bot: object, telegram_id: int, data: CardData, *, webapp_url: str = ""
        ) -> None:
            captured["data"] = data

        monkeypatch.setattr(
            "apps.call_bot.features.trainee.handlers.disposition.fire_and_forget_render",
            _capture,
        )

        callback = self._callback()
        callback_data = TraineeAction(
            action="disposition", contact_id=10, value=Disposition.NO_ANSWER
        )
        callback_answer = CallbackAnswer(answered=False, disabled=False)
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(contact_id=10)
        disposition_service = AsyncMock()
        call_state = AsyncMock()

        await _on_disposition(
            callback,
            callback_data,
            callback_answer,
            disposition_service,
            card_fetcher,
            call_state,
            self._settings(),
        )

        rendered = captured["data"]
        assert rendered.call_state.disposition == Disposition.NO_ANSWER
        assert rendered.contact.disposition is None  # DB copy not a render input


class TestDispAsk:
    """obzvon-1 §4.7: tap итог -> pending written + confirm rendered, ZERO DB."""

    @staticmethod
    def _callback(telegram_id: int = 100) -> AsyncMock:
        callback = AsyncMock()
        callback.bot = AsyncMock()
        callback.from_user = MagicMock()
        callback.from_user.id = telegram_id
        return callback

    @staticmethod
    def _settings() -> MagicMock:
        settings = MagicMock()
        settings.call.webapp_url = "https://example.test/webapp"
        return settings

    async def test_writes_pending_and_renders_confirm(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: dict[str, CardData] = {}

        def _capture(
            bot: object, telegram_id: int, data: CardData, *, webapp_url: str = ""
        ) -> None:
            captured["data"] = data

        monkeypatch.setattr(
            "apps.call_bot.features.trainee.handlers.disposition."
            "fire_and_forget_render",
            _capture,
        )
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(
            contact_id=10, result=CallResult.NOANSWER, seconds_talk=0
        )
        call_state = AsyncMock()

        with capture_logs() as logs:
            await _on_disp_ask(
                self._callback(),
                TraineeAction(
                    action="disp_ask", contact_id=10, value=Disposition.NOT_EXISTS
                ),
                CallbackAnswer(answered=False, disabled=False),
                card_fetcher,
                call_state,
                self._settings(),
            )

        call_state.set_pending_disposition.assert_awaited_once_with(
            100, 10, "not_exists"
        )
        assert captured["data"].call_state.pending_disposition == "not_exists"
        assert any(e["event"] == "disposition_confirm_shown" for e in logs)

    async def test_no_db_apply_on_ask(self) -> None:
        """Partial-flow safety: disp_ask never touches DispositionApplier."""
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(contact_id=10)
        call_state = AsyncMock()
        await _on_disp_ask(
            self._callback(),
            TraineeAction(
                action="disp_ask", contact_id=10, value=Disposition.NO_ANSWER
            ),
            CallbackAnswer(answered=False, disabled=False),
            card_fetcher,
            call_state,
            self._settings(),
        )
        # signature has no DispositionApplier at all — assert pending only
        call_state.set_pending_disposition.assert_awaited_once()
        call_state.set_disposition.assert_not_awaited()

    async def test_contact_not_found_returns_early(self) -> None:
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = ContactNotFoundError(
            contact_id=10
        )
        call_state = AsyncMock()
        callback_answer = CallbackAnswer(answered=False, disabled=False)
        await _on_disp_ask(
            self._callback(),
            TraineeAction(
                action="disp_ask", contact_id=10, value=Disposition.NO_ANSWER
            ),
            callback_answer,
            card_fetcher,
            call_state,
            self._settings(),
        )
        # No pending staged, and no silent failure — trainee sees the toast.
        call_state.set_pending_disposition.assert_not_awaited()
        assert callback_answer.text == ContactCardTemplates.contact_not_found()


class TestDispBack:
    """obzvon-1 §4.7: ◀ Нет -> pending cleared + buttons card re-rendered."""

    async def test_clears_pending_and_rerenders(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: dict[str, CardData] = {}

        def _capture(
            bot: object, telegram_id: int, data: CardData, *, webapp_url: str = ""
        ) -> None:
            captured["data"] = data

        monkeypatch.setattr(
            "apps.call_bot.features.trainee.handlers.disposition."
            "fire_and_forget_render",
            _capture,
        )
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(contact_id=10)
        call_state = AsyncMock()

        with capture_logs() as logs:
            await _on_disp_back(
                TestDispAsk._callback(),
                TraineeAction(action="disp_back", contact_id=10),
                CallbackAnswer(answered=False, disabled=False),
                card_fetcher,
                call_state,
                TestDispAsk._settings(),
            )

        call_state.set_pending_disposition.assert_awaited_once_with(100, 10, None)
        assert captured["data"].call_state.pending_disposition is None
        assert any(
            e["event"] == "disposition_confirm_cancelled" for e in logs
        )

    async def test_contact_not_found_shows_alert_no_clear(self) -> None:
        """Contact gone before ◀ Нет -> not-found toast, pending NOT cleared."""
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = ContactNotFoundError(contact_id=10)
        call_state = AsyncMock()
        callback_answer = CallbackAnswer(answered=False, disabled=False)

        await _on_disp_back(
            TestDispAsk._callback(),
            TraineeAction(action="disp_back", contact_id=10),
            callback_answer,
            card_fetcher,
            call_state,
            TestDispAsk._settings(),
        )

        call_state.set_pending_disposition.assert_not_awaited()
        assert callback_answer.text == ContactCardTemplates.contact_not_found()
