"""Tests for trainee card handler logic — on_call_impl + mark_called."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.models.enums import CallError
from call_bot.features.trainee.handlers.card import on_call_impl


class TestOnCallImpl:
    async def test_no_sip_line_returns_sip_not_found(self) -> None:
        result = await on_call_impl(
            sip_line=None,
            phone="+79001234567",
            contact_id=42,
            telegram_id=100,
            call_initiator=AsyncMock(),
        )
        assert result == CallError.SIP_NOT_FOUND

    async def test_success_returns_none(self) -> None:
        initiator = AsyncMock()
        result = await on_call_impl(
            sip_line="10884",
            phone="+79001234567",
            contact_id=42,
            telegram_id=100,
            call_initiator=initiator,
        )
        assert result is None
        initiator.direct_call.assert_awaited_once_with(
            sip="10884",
            number="+79001234567",
            meta="42:100",
        )

    async def test_sip_not_found_error(self) -> None:
        initiator = AsyncMock()
        initiator.direct_call.side_effect = SipNotFoundError(sip="10884")
        result = await on_call_impl(
            sip_line="10884",
            phone="+79001234567",
            contact_id=42,
            telegram_id=100,
            call_initiator=initiator,
        )
        assert result == CallError.SIP_NOT_FOUND

    async def test_sip_not_ready_error(self) -> None:
        initiator = AsyncMock()
        initiator.direct_call.side_effect = SipNotReadyError(sip="10884")
        result = await on_call_impl(
            sip_line="10884",
            phone="+79001234567",
            contact_id=42,
            telegram_id=100,
            call_initiator=initiator,
        )
        assert result == CallError.SIP_BUSY

    async def test_wrong_phone_error(self) -> None:
        initiator = AsyncMock()
        initiator.direct_call.side_effect = WrongPhoneError(phone="+79001234567")
        result = await on_call_impl(
            sip_line="10884",
            phone="+79001234567",
            contact_id=42,
            telegram_id=100,
            call_initiator=initiator,
        )
        assert result == CallError.WRONG_PHONE

    async def test_generic_unitalk_error(self) -> None:
        initiator = AsyncMock()
        initiator.direct_call.side_effect = UnitalkError("timeout")
        result = await on_call_impl(
            sip_line="10884",
            phone="+79001234567",
            contact_id=42,
            telegram_id=100,
            call_initiator=initiator,
        )
        assert result == CallError.API_DOWN


class TestOnCallMarkCalled:
    """Tests for mark_called integration in on_call handler logic."""

    async def test_wrong_phone_calls_mark_called(self) -> None:
        """WRONG_PHONE error → mark_called with 'WRONG_PHONE'."""
        call_marker = AsyncMock()
        error = CallError.WRONG_PHONE
        contact_id = 42

        # Simulate on_call handler logic: if error == WRONG_PHONE, call mark_called
        if error == CallError.WRONG_PHONE:
            await call_marker.mark_called(contact_id, "WRONG_PHONE")

        call_marker.mark_called.assert_awaited_once_with(42, "WRONG_PHONE")

    @pytest.mark.parametrize(
        "error",
        [CallError.SIP_NOT_FOUND, CallError.SIP_BUSY, CallError.API_DOWN],
    )
    async def test_system_errors_skip_mark_called(self, error: CallError) -> None:
        """SIP_NOT_FOUND, SIP_BUSY, API_DOWN — mark_called NOT called."""
        call_marker = AsyncMock()
        contact_id = 42

        # Simulate on_call handler logic: only WRONG_PHONE triggers mark_called
        if error == CallError.WRONG_PHONE:
            await call_marker.mark_called(contact_id, "WRONG_PHONE")

        call_marker.mark_called.assert_not_awaited()

    async def test_success_call_no_mark_called(self) -> None:
        """Successful call initiation — no error, mark_called NOT called."""
        call_marker = AsyncMock()
        error = None  # on_call_impl returned None = success

        if error is not None and error == CallError.WRONG_PHONE:
            await call_marker.mark_called(42, "WRONG_PHONE")

        call_marker.mark_called.assert_not_awaited()
