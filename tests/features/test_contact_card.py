"""Tests for contact card window getter."""

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest

from call_bot.errors import (
    ContactNotFoundError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.features.manager.dialog.windows.contact_card import (
    contact_card_getter_impl,
    on_call_impl,
)
from call_bot.models.contact import Contact
from call_bot.services.protocols import CallInitiator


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


class TestContactCardGetter:
    @pytest.mark.asyncio
    async def test_returns_contact_fields(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
        )

        assert result["phone"] == "+79001234567"
        assert result["name"] == "Anna"
        assert result["city"] == "Moscow"
        assert result["age"] == 28
        assert result["contact_id"] == 42
        reader.get_by_id.assert_awaited_once_with(42)

    @pytest.mark.asyncio
    async def test_builds_card_text_with_all_fields(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()

        result: dict[str, Any] = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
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

        result: dict[str, Any] = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
        )

        assert "+79001234567" in result["card_text"]

    @pytest.mark.asyncio
    async def test_propagates_contact_not_found(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.side_effect = ContactNotFoundError(contact_id=999)

        with pytest.raises(ContactNotFoundError):
            await contact_card_getter_impl(
                contact_id=999,
                reader=reader,
            )

    @pytest.mark.asyncio
    async def test_name_fallback_to_phone_when_none(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(name=None)

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
        )

        assert result["name"] == "+79001234567"


class TestOnCallImpl:
    @pytest.mark.asyncio
    async def test_success(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        error = await on_call_impl(
            sip_line="10001",
            phone="+998901234567",
            contact_id=42,
            call_initiator=initiator,
        )
        assert error is None
        initiator.direct_call.assert_called_once_with(
            sip="10001",
            number="+998901234567",
            meta="42",
        )

    @pytest.mark.asyncio
    async def test_no_sip_line(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        error = await on_call_impl(
            sip_line=None,
            phone="+998901234567",
            contact_id=1,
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
            call_initiator=initiator,
        )
        assert error is not None
