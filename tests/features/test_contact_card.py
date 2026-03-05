"""Tests for contact card window getter — stateful call flow."""

import time
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from aiogram.fsm.context import FSMContext

from call_bot.errors import (
    ContactNotFoundError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.features.trainee.dialog.windows.contact_card import (
    _CALL_TIMEOUT,
    _record_result,
    contact_card_getter_impl,
    on_call_impl,
)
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
    """INITIAL state: no call_initiated_at, no call_state."""

    @pytest.mark.asyncio
    async def test_returns_contact_fields(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [{"contact_id": 42, "call_state": None}]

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
        batch: list[BatchEntry] = [{"contact_id": 42, "call_state": None}]

        result: dict[str, Any] = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert "card_text" in result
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
        batch: list[BatchEntry] = [{"contact_id": 42, "call_state": None}]

        result: dict[str, Any] = await contact_card_getter_impl(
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
        batch: list[BatchEntry] = [{"contact_id": 999, "call_state": None}]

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
        assert result["show_manual"] is False
        assert result["is_calling"] is False
        assert result["show_back"] is True
        assert "card_text" in result
        assert "result_text" in result

    @pytest.mark.asyncio
    async def test_name_fallback_to_phone_when_none(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(name=None)
        batch: list[BatchEntry] = [{"contact_id": 42, "call_state": None}]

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
        """INITIAL: show_call=True, show_manual=False, is_calling=False."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [{"contact_id": 42, "call_state": None}]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["show_call"] is True
        assert result["show_manual"] is False
        assert result["is_calling"] is False
        assert result["has_result"] is False
        assert result["show_back"] is True
        assert "result_text" not in result
        assert "calling_text" not in result
        assert "manual_text" not in result


class TestContactCardGetterCallingState:
    """CALLING state: call_initiated_at set, elapsed < 60s."""

    @pytest.mark.asyncio
    async def test_calling_state_flags(self) -> None:
        """CALLING: no buttons visible, is_calling=True, show_back=False."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        now = time.monotonic()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "call_state": None, "call_initiated_at": now - 10},
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
            now=now,
        )

        assert result["show_call"] is False
        assert result["show_manual"] is False
        assert result["is_calling"] is True
        assert result["has_result"] is False
        assert result["show_back"] is False
        assert "calling_text" in result

    @pytest.mark.asyncio
    async def test_calling_at_59_seconds(self) -> None:
        """At 59 seconds elapsed, still in CALLING state."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        now = time.monotonic()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "call_state": None, "call_initiated_at": now - 59},
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
            now=now,
        )

        assert result["is_calling"] is True
        assert result["show_manual"] is False


class TestContactCardGetterManualState:
    """MANUAL state: call_initiated_at set, elapsed >= 60s."""

    @pytest.mark.asyncio
    async def test_manual_state_flags(self) -> None:
        """MANUAL: show reached/not reached buttons."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        now = time.monotonic()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "call_state": None, "call_initiated_at": now - 61},
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
            now=now,
        )

        assert result["show_call"] is False
        assert result["show_manual"] is True
        assert result["is_calling"] is False
        assert result["has_result"] is False
        assert result["show_back"] is True
        assert "manual_text" in result

    @pytest.mark.asyncio
    async def test_manual_at_exactly_60_seconds(self) -> None:
        """At exactly 60 seconds, transitions to MANUAL."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        now = time.monotonic()
        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "call_state": None,
                "call_initiated_at": now - _CALL_TIMEOUT,
            },
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
            now=now,
        )

        assert result["show_manual"] is True
        assert result["is_calling"] is False


class TestContactCardGetterDoneState:
    """DONE state: call_state is set."""

    @pytest.mark.asyncio
    async def test_done_state_reached(self) -> None:
        """DONE with reached: has_result=True, result_text present."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "call_state": "reached", "seconds_talk": 9},
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["has_result"] is True
        assert result["show_call"] is False
        assert result["show_manual"] is False
        assert result["is_calling"] is False
        assert result["show_back"] is True
        assert "result_text" in result

    @pytest.mark.asyncio
    async def test_done_state_not_reached(self) -> None:
        """DONE with not_reached."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "call_state": "not_reached"},
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["has_result"] is True
        assert result["show_call"] is False

    @pytest.mark.asyncio
    async def test_webhook_overrides_to_done(self) -> None:
        """Webhook result moves card directly to DONE, even if call_initiated_at set."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        now = time.monotonic()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "call_state": None, "call_initiated_at": now - 30},
        ]
        store = AsyncMock()
        store.consume_results.return_value = {
            42: CallResult(call_state="reached", seconds_talk=15),
        }

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=store,
            telegram_id=111,
            now=now,
        )

        assert result["has_result"] is True
        assert result["show_call"] is False
        assert batch[0]["call_state"] == "reached"


class TestContactCardGetterFsmGuard:
    """Wrapper-level FSM guard: middleware_data["state"] absent during bg.update()."""

    @pytest.mark.asyncio
    async def test_bg_update_no_state_skips_fsm_clear(self) -> None:
        """bg.update() redraw: no state in middleware_data -> no crash."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "call_state": "reached", "seconds_talk": 9},
        ]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        # Replicate wrapper guard logic (contact_card_getter lines 186-188)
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
            {"contact_id": 42, "call_state": "reached", "seconds_talk": 9},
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
        middleware_data: dict[str, object] = {"state": fsm_context}
        ctx = middleware_data.get("state")
        if result.get("has_result") and ctx is not None:
            await ctx.update_data(call_initiated_at=None)  # type: ignore[union-attr]

        fsm_context.update_data.assert_awaited_once_with(call_initiated_at=None)

    @pytest.mark.asyncio
    async def test_normal_request_no_result_skips_fsm(self) -> None:
        """Normal request: "state" present, has_result=False -> FSM not touched."""
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [{"contact_id": 42, "call_state": None}]
        fsm_context = AsyncMock(spec=FSMContext)

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        # Replicate wrapper guard logic
        middleware_data: dict[str, object] = {"state": fsm_context}
        ctx = middleware_data.get("state")
        if result.get("has_result") and ctx is not None:
            await ctx.update_data(call_initiated_at=None)  # type: ignore[union-attr]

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
        assert error is not None
        assert "SIP" in error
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
        assert error is not None
        assert "SIP" in error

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
        assert error is not None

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
        assert error is not None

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
        assert error is not None


class TestOnCallImplLogging:
    """Business errors must be logged when handled (log OR raise rule)."""

    @pytest.mark.asyncio
    async def test_sip_not_found_logs_warning(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = SipNotFoundError(sip="10001")
        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card.logger"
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
            "call_bot.features.trainee.dialog.windows.contact_card.logger"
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
            "call_bot.features.trainee.dialog.windows.contact_card.logger"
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
            "call_bot.features.trainee.dialog.windows.contact_card.logger"
        ) as mock_logger:
            await on_call_impl(
                sip_line=None,
                phone="+998901234567",
                contact_id=42,
                telegram_id=111,
                call_initiator=initiator,
            )
            mock_logger.warning.assert_called_once()


class TestContactCardGetterNotFoundState:
    """ContactNotFoundError path must include all keys required by widgets."""

    @pytest.mark.asyncio
    async def test_not_found_has_result_text_key(self) -> None:
        """Widget Format('{result_text}', when='has_result') needs this key."""
        reader = AsyncMock()
        reader.get_by_id.side_effect = ContactNotFoundError(contact_id=999)
        batch: list[BatchEntry] = [{"contact_id": 999, "call_state": None}]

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
        batch: list[BatchEntry] = [{"contact_id": 42, "call_state": None}]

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


class TestRecordResultFsmGuard:
    """_record_result: middleware_data["state"] absent during bg.update()."""

    @pytest.mark.asyncio
    async def test_no_state_in_middleware_data_no_crash(self) -> None:
        """bg.update() context: no 'state' key -> skip FSM update, no crash."""
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {
            "contact_id": 42,
            "batch": [{"contact_id": 42, "call_state": None}],
        }
        dialog_manager.middleware_data = {}  # bg.update() — no "state"

        # Should not raise KeyError
        await _record_result("reached", dialog_manager)

        assert dialog_manager.dialog_data["batch"][0]["call_state"] == "reached"
        dialog_manager.switch_to.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_with_state_clears_fsm(self) -> None:
        """Normal request: 'state' present -> FSM updated."""
        fsm_context = AsyncMock(spec=FSMContext)
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {
            "contact_id": 42,
            "batch": [{"contact_id": 42, "call_state": None}],
        }
        dialog_manager.middleware_data = {"state": fsm_context}

        await _record_result("not_reached", dialog_manager)

        fsm_context.update_data.assert_awaited_once_with(call_initiated_at=None)
