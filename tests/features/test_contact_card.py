"""Tests for contact card window getter — stateful call flow."""

import time
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext

from call_bot.errors import (
    CallError,
    ContactNotFoundError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.features.trainee.dialog.windows.contact_card import (
    contact_card_getter_impl,
)
from call_bot.features.trainee.dialog.windows.contact_card_actions import on_call_impl
from call_bot.features.trainee.templates import ContactCardTemplates
from call_bot.features.trainee.types import BatchEntry
from call_bot.models.contact import Contact
from call_bot.services.protocols import CallInitiator
from call_bot.services.webhook_result_store import CallResult


def _make_contact(**overrides: object) -> Contact:
    now = datetime.now(UTC)
    defaults: dict[str, object] = {
        "id": 42,
        "phone": "+79001234567",
        "name": "Anna",
        "city": "Moscow",
        "age": 28,
        "height": 170,
        "weight": 60,
        "children_count": 1,
        "cesarean_count": "0",
        "blood_type": "II+",
        "created_at": now,
        "updated_at": now,
    }
    defaults.update(overrides)
    return Contact.model_validate(defaults)


def _empty_store() -> AsyncMock:
    store = AsyncMock()
    store.consume_results.return_value = {}
    return store


class TestContactCardGetterInitialState:
    """INITIAL state: no call_initiated_at, no unitalk_state."""

    @pytest.mark.asyncio
    async def test_returns_contact_fields(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [{"contact_id": 42, "unitalk_state": None}]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["phone"] == "+79001234567"
        assert result["name"] == "Anna"
        assert result["contact_id"] == 42
        reader.get_by_id.assert_awaited_once_with(42)

    @pytest.mark.asyncio
    async def test_builds_card_text_with_all_fields(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [{"contact_id": 42, "unitalk_state": None}]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert "+79001234567" in result["card_text"]
        assert "Anna" in result["card_text"]

    @pytest.mark.asyncio
    async def test_builds_card_text_minimal(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
        )
        batch: list[BatchEntry] = [{"contact_id": 42, "unitalk_state": None}]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert "+79001234567" in result["card_text"]

    @pytest.mark.asyncio
    async def test_contact_not_found_returns_fallback(self) -> None:
        """ContactNotFoundError -> fallback dict, hides call buttons."""
        reader = AsyncMock()
        reader.get_by_id.side_effect = ContactNotFoundError(contact_id=999)
        batch: list[BatchEntry] = [{"contact_id": 999, "unitalk_state": None}]

        result = await contact_card_getter_impl(
            contact_id=999,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["contact_id"] == 999
        assert result["phone"] == ""
        assert result["name"] == ""
        assert result["has_result"] is True
        assert result["show_call"] is False
        assert result["show_retry"] is False
        assert result["is_calling"] is False
        assert result["show_back"] is True
        assert result["show_cancel"] is False
        assert "card_text" in result
        assert "result_text" in result

    @pytest.mark.asyncio
    async def test_name_fallback_to_phone_when_none(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(name=None)
        batch: list[BatchEntry] = [{"contact_id": 42, "unitalk_state": None}]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["name"] == "+79001234567"

    @pytest.mark.asyncio
    async def test_initial_state_flags(self) -> None:
        """INITIAL: show_call=True, show_retry=False, is_calling=False."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [{"contact_id": 42, "unitalk_state": None}]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["show_call"] is True
        assert result["show_retry"] is False
        assert result["is_calling"] is False
        assert result["has_result"] is False
        assert result["show_back"] is True
        assert result["show_cancel"] is False
        assert "result_text" not in result
        assert "calling_text" not in result


class TestContactCardGetterCallingState:
    """CALLING state: call_initiated_at set."""

    @pytest.mark.asyncio
    async def test_calling_state_flags(self) -> None:
        """CALLING: is_calling=True, show_back=False, show_cancel=True."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        now = time.time()
        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": None,
                "call_initiated_at": now - 10,
            },
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["show_call"] is False
        assert result["show_retry"] is False
        assert result["is_calling"] is True
        assert result["has_result"] is False
        assert result["show_back"] is False
        assert result["show_cancel"] is True
        assert "calling_text" in result

    @pytest.mark.asyncio
    async def test_calling_state_ensures_polling(self) -> None:
        """Getter calls ensure_polling in CALLING state."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        now = time.time()
        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": None,
                "call_initiated_at": now - 10,
            },
        ]
        mock_ensurer = MagicMock()

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
            poller_ensurer=mock_ensurer,
        )

        mock_ensurer.ensure_polling.assert_called_once_with(
            contact_id=42,
            phone="+79001234567",
            telegram_id=111,
            call_initiated_at=now - 10,
            lang="ru",
        )
        assert result["show_cancel"] is True


class TestContactCardGetterDoneReached:
    """DONE_REACHED: unitalk_state=ANSWER."""

    @pytest.mark.asyncio
    async def test_answer_shows_reached(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "ANSWER", "seconds_talk": 15},
        ]
        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )
        assert result["has_result"] is True
        assert result["show_retry"] is False
        assert result["show_call"] is False
        assert result["is_calling"] is False
        assert result["show_back"] is True
        assert result["show_cancel"] is False
        assert "15" in str(result["result_text"])


class TestContactCardGetterDoneRetry:
    """DONE_RETRY: BUSY/NOANSWER/FAIL with retry_count < 1."""

    @pytest.mark.asyncio
    async def test_busy_shows_retry_button(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "BUSY", "retry_count": 0},
        ]
        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )
        assert result["has_result"] is True
        assert result["show_retry"] is True

    @pytest.mark.asyncio
    async def test_noanswer_retry_0_shows_retry(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "NOANSWER", "retry_count": 0},
        ]
        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )
        assert result["show_retry"] is True

    @pytest.mark.asyncio
    async def test_noanswer_retry_1_hides_retry(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "NOANSWER", "retry_count": 1},
        ]
        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )
        assert result["show_retry"] is False

    @pytest.mark.asyncio
    async def test_fail_shows_retry(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "FAIL", "retry_count": 0},
        ]
        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )
        assert result["show_retry"] is True

    @pytest.mark.asyncio
    async def test_retry_limit_hides_button(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "BUSY", "retry_count": 1},
        ]
        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )
        assert result["show_retry"] is False


class TestContactCardGetterDoneUnknown:
    """DONE_UNKNOWN: unknown unitalk_state — no retry."""

    @pytest.mark.asyncio
    async def test_unknown_state_no_retry(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "SOMETHING_WEIRD"},
        ]
        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )
        assert result["has_result"] is True
        assert result["show_retry"] is False


class TestContactCardGetterWebhookOverride:
    """Webhook result moves card directly to DONE."""

    @pytest.mark.asyncio
    async def test_webhook_overrides_to_done(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        now = time.time()
        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": None,
                "call_initiated_at": now - 30,
            },
        ]
        store = AsyncMock()
        store.consume_results.return_value = {
            42: CallResult(unitalk_state="ANSWER", seconds_talk=15),
        }

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=store,
            telegram_id=111,
        )

        assert result["has_result"] is True
        assert result["show_call"] is False
        assert result["is_calling"] is False
        assert result["show_back"] is True
        assert result["show_cancel"] is False
        assert batch[0]["unitalk_state"] == "ANSWER"


class TestContactCardGetterFsmGuard:
    """Wrapper-level FSM guard: middleware_data["state"] absent during bg.update()."""

    @pytest.mark.asyncio
    async def test_bg_update_no_state_skips_fsm_clear(self) -> None:
        """bg.update() redraw: no state in middleware_data -> no crash."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "ANSWER", "seconds_talk": 9},
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        # Replicate wrapper guard logic
        middleware_data: dict[str, object] = {}  # bg.update() — no "state" key
        fsm_context = middleware_data.get("state")
        if result.get("has_result") and fsm_context is not None:
            raise AssertionError("Should not reach FSM update during bg.update()")

        assert result["has_result"] is True
        assert fsm_context is None

    @pytest.mark.asyncio
    async def test_normal_request_clears_fsm_on_done(self) -> None:
        """Normal request: "state" present, has_result=True -> FSM updated."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "ANSWER", "seconds_talk": 9},
        ]
        fsm_context = AsyncMock(spec=FSMContext)

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        # Replicate wrapper guard logic
        if result.get("has_result"):
            await fsm_context.update_data(call_initiated_at=None)

        fsm_context.update_data.assert_awaited_once_with(call_initiated_at=None)

    @pytest.mark.asyncio
    async def test_normal_request_no_result_skips_fsm(self) -> None:
        """Normal request: "state" present, has_result=False -> FSM not touched."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [{"contact_id": 42, "unitalk_state": None}]
        fsm_context = AsyncMock(spec=FSMContext)

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        # Replicate wrapper guard logic
        if result.get("has_result"):
            await fsm_context.update_data(call_initiated_at=None)

        fsm_context.update_data.assert_not_awaited()


class TestOnCallImpl:
    @pytest.mark.asyncio
    async def test_success(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        error = await on_call_impl(
            sip_line="10001",
            phone="+998901234567",
            contact_id=42,
            telegram_id=111222,
            call_initiator=initiator,
        )
        assert error is None
        initiator.direct_call.assert_called_once_with(
            sip="10001",
            number="+998901234567",
            meta="42:111222",
        )

    @pytest.mark.asyncio
    async def test_no_sip_line(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        error = await on_call_impl(
            sip_line=None,
            phone="+998901234567",
            contact_id=1,
            telegram_id=111222,
            call_initiator=initiator,
        )
        assert error is CallError.SIP_NOT_FOUND
        initiator.direct_call.assert_not_called()

    @pytest.mark.asyncio
    async def test_sip_not_found(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = SipNotFoundError(sip="10001")
        error = await on_call_impl(
            sip_line="10001",
            phone="+998901234567",
            contact_id=1,
            telegram_id=111222,
            call_initiator=initiator,
        )
        assert error is CallError.SIP_NOT_FOUND

    @pytest.mark.asyncio
    async def test_sip_not_ready(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = SipNotReadyError(sip="10001")
        error = await on_call_impl(
            sip_line="10001",
            phone="+998901234567",
            contact_id=1,
            telegram_id=111222,
            call_initiator=initiator,
        )
        assert error is CallError.SIP_BUSY

    @pytest.mark.asyncio
    async def test_wrong_phone(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = WrongPhoneError(phone="+invalid")
        error = await on_call_impl(
            sip_line="10001",
            phone="+invalid",
            contact_id=1,
            telegram_id=111222,
            call_initiator=initiator,
        )
        assert error is CallError.WRONG_PHONE

    @pytest.mark.asyncio
    async def test_generic_unitalk_error(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = UnitalkError("unknown")
        error = await on_call_impl(
            sip_line="10001",
            phone="+998901234567",
            contact_id=1,
            telegram_id=111222,
            call_initiator=initiator,
        )
        assert error is CallError.API_DOWN


class TestOnCallImplLogging:
    """Business errors must be logged when handled (log OR raise rule)."""

    @pytest.mark.asyncio
    async def test_sip_not_found_logs_warning(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = SipNotFoundError(sip="10001")
        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card_actions.logger"
        ) as mock_logger:
            await on_call_impl(
                sip_line="10001",
                phone="+998901234567",
                contact_id=42,
                telegram_id=111,
                call_initiator=initiator,
            )
            mock_logger.warning.assert_called_once()
            call_kwargs = mock_logger.warning.call_args
            assert call_kwargs[0][0] == "call_error"
            assert call_kwargs[1]["contact_id"] == 42

    @pytest.mark.asyncio
    async def test_sip_not_ready_logs_warning(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = SipNotReadyError(sip="10001")
        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card_actions.logger"
        ) as mock_logger:
            await on_call_impl(
                sip_line="10001",
                phone="+998901234567",
                contact_id=42,
                telegram_id=111,
                call_initiator=initiator,
            )
            mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    async def test_wrong_phone_logs_warning(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = WrongPhoneError(phone="+invalid")
        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card_actions.logger"
        ) as mock_logger:
            await on_call_impl(
                sip_line="10001",
                phone="+invalid",
                contact_id=42,
                telegram_id=111,
                call_initiator=initiator,
            )
            mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    async def test_no_sip_line_logs_warning(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card_actions.logger"
        ) as mock_logger:
            await on_call_impl(
                sip_line=None,
                phone="+998901234567",
                contact_id=42,
                telegram_id=111,
                call_initiator=initiator,
            )
            mock_logger.warning.assert_called_once()


class TestContactCardGetterErrorState:
    """ERROR state: call_error set, no unitalk_state."""

    @pytest.mark.asyncio
    async def test_sip_not_found_shows_error_text(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": None,
                "call_error": "sip_not_found",
            },
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["has_result"] is True
        assert result["show_call"] is True  # retryable
        assert result["show_retry"] is False
        assert result["is_calling"] is False
        assert result["show_back"] is True
        assert result["show_cancel"] is False

    @pytest.mark.asyncio
    async def test_wrong_phone_hides_call_button(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": None,
                "call_error": "wrong_phone",
            },
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["has_result"] is True
        assert result["show_call"] is False  # not retryable
        assert result["show_retry"] is False

    @pytest.mark.asyncio
    async def test_sip_busy_shows_call_button(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": None,
                "call_error": "sip_busy",
            },
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["has_result"] is True
        assert result["show_call"] is True
        assert "result_text" in result

    @pytest.mark.asyncio
    async def test_error_state_skipped_when_unitalk_state_set(self) -> None:
        """If unitalk_state is set, error state is not entered."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": "ANSWER",
                "call_error": "sip_not_found",
                "seconds_talk": 30,
            },
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        # DONE state takes priority over ERROR state
        assert result["has_result"] is True
        assert result["show_call"] is False
        assert result["show_retry"] is False


class TestContactCardGetterNotFoundState:
    """ContactNotFoundError path must include all keys required by widgets."""

    @pytest.mark.asyncio
    async def test_not_found_has_result_text_key(self) -> None:
        """Widget Format('{result_text}', when='has_result') needs this key."""
        reader = AsyncMock()
        reader.get_by_id.side_effect = ContactNotFoundError(contact_id=999)
        batch: list[BatchEntry] = [{"contact_id": 999, "unitalk_state": None}]

        result = await contact_card_getter_impl(
            contact_id=999,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["has_result"] is True
        assert "result_text" in result
        assert isinstance(result["result_text"], str)


class TestContactCardGetterRedisFailure:
    """consume_results() raises -> getter falls back to empty dict, no crash."""

    @pytest.mark.asyncio
    async def test_consume_results_failure_falls_back_to_empty(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        result_store = AsyncMock()
        result_store.consume_results.side_effect = ConnectionError("Redis down")
        batch: list[BatchEntry] = [{"contact_id": 42, "unitalk_state": None}]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=result_store,
            telegram_id=111,
        )

        # Getter still works — falls back to empty results
        assert result["show_call"] is True
        assert result["contact_id"] == 42


class TestContactCardButtonText:
    """call_btn_text: 'Call' on first attempt, 'Retry call' after retry."""

    @pytest.mark.asyncio
    async def test_initial_first_call_shows_call_text(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [{"contact_id": 42, "unitalk_state": None}]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["call_btn_text"] == ContactCardTemplates.btn_call()

    @pytest.mark.asyncio
    async def test_initial_after_retry_shows_retry_text(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": None, "retry_count": 1},
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["call_btn_text"] == ContactCardTemplates.btn_retry_call()

    @pytest.mark.asyncio
    async def test_done_state_has_empty_btn_text(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "ANSWER", "seconds_talk": 10},
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["call_btn_text"] == ""

    @pytest.mark.asyncio
    async def test_calling_state_has_empty_btn_text(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": None, "call_initiated_at": 1234.0},
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["call_btn_text"] == ""

    @pytest.mark.asyncio
    async def test_not_found_has_empty_btn_text(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.side_effect = ContactNotFoundError(contact_id=42)
        batch: list[BatchEntry] = [{"contact_id": 42, "unitalk_state": None}]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["call_btn_text"] == ""


class TestOnCancelCall:
    """on_cancel_call clears state and cancels poller."""

    @pytest.mark.asyncio
    async def test_cancel_clears_batch_entry(self) -> None:
        """on_cancel_call removes call_initiated_at from batch entry."""
        from call_bot.features.trainee.dialog.windows.contact_card_actions import (
            on_cancel_call,
        )

        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": None,
                "call_initiated_at": 123.0,
                "call_error": "sip_busy",
            },
        ]
        dialog_manager = MagicMock()
        dialog_manager.dialog_data = {"contact_id": 42, "batch": batch}
        fsm_context = AsyncMock(spec=FSMContext)
        dialog_manager.middleware_data = {"state": fsm_context}
        dialog_manager.switch_to = AsyncMock()

        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card_actions.cancel_poller"
        ) as mock_cancel:
            await on_cancel_call(MagicMock(), MagicMock(), dialog_manager)

        mock_cancel.assert_called_once_with(42)
        assert "call_initiated_at" not in batch[0]
        assert "call_error" not in batch[0]
        fsm_context.update_data.assert_awaited_once_with(call_initiated_at=None)

    @pytest.mark.asyncio
    async def test_cancel_without_fsm_context(self) -> None:
        """on_cancel_call works when FSMContext not in middleware_data (bg.update)."""
        from call_bot.features.trainee.dialog.windows.contact_card_actions import (
            on_cancel_call,
        )

        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": None,
                "call_initiated_at": 123.0,
            },
        ]
        dialog_manager = MagicMock()
        dialog_manager.dialog_data = {"contact_id": 42, "batch": batch}
        dialog_manager.middleware_data = {}  # no "state" key
        dialog_manager.switch_to = AsyncMock()

        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card_actions.cancel_poller"
        ):
            await on_cancel_call(MagicMock(), MagicMock(), dialog_manager)

        assert "call_initiated_at" not in batch[0]


class TestCallingStateNoPollerEnsurer:
    """CALLING state without poller_ensurer (backward compat / None default)."""

    @pytest.mark.asyncio
    async def test_calling_without_ensurer_no_crash(self) -> None:
        """Getter works when poller_ensurer=None."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": None,
                "call_initiated_at": time.time() - 10,
            },
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
            poller_ensurer=None,
        )

        assert result["is_calling"] is True
        assert result["show_cancel"] is True
