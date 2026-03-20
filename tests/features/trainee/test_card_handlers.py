"""Tests for trainee card handler logic — on_call_impl."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import (
    CallError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.features.trainee.handlers.card import on_call_impl


class TestOnCallImpl:
    @pytest.mark.asyncio
    async def test_no_sip_line_returns_sip_not_found(self) -> None:
        result = await on_call_impl(
            sip_line=None,
            phone="+79001234567",
            contact_id=42,
            telegram_id=100,
            call_initiator=AsyncMock(),
        )
        assert result == CallError.SIP_NOT_FOUND

    @pytest.mark.asyncio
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
            sip="10884", number="+79001234567", meta="42:100",
        )

    @pytest.mark.asyncio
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

    @pytest.mark.asyncio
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

    @pytest.mark.asyncio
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

    @pytest.mark.asyncio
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
