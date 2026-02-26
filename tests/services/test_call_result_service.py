"""Tests for CallResultService."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.models.contact import Contact
from call_bot.services.call_result_service import CallResultService
from call_bot.services.results import CallResult


def _make_contact(contact_id: int, phone: str, status: str = "new") -> Contact:
    now = datetime.now(UTC)
    return Contact(
        id=contact_id, phone=phone, status=status, created_at=now, updated_at=now
    )


class TestRecord:
    @pytest.mark.asyncio
    async def test_record_reached(self) -> None:
        writer = AsyncMock()
        writer.update.return_value = _make_contact(42, "+79001111111", status="called")
        service = CallResultService(writer=writer)

        result = await service.record(contact_id=42, reached=True)

        assert isinstance(result, CallResult)
        assert result.contact_id == 42
        assert result.status == "called"
        writer.update.assert_awaited_once_with(42, {"status": "called"})

    @pytest.mark.asyncio
    async def test_record_not_reached(self) -> None:
        writer = AsyncMock()
        writer.update.return_value = _make_contact(
            42, "+79001111111", status="not_reached"
        )
        service = CallResultService(writer=writer)

        result = await service.record(contact_id=42, reached=False)

        assert result.status == "not_reached"
        writer.update.assert_awaited_once_with(42, {"status": "not_reached"})

    @pytest.mark.asyncio
    async def test_propagates_contact_not_found(self) -> None:
        from call_bot.errors import ContactNotFoundError

        writer = AsyncMock()
        writer.update.side_effect = ContactNotFoundError(contact_id=99)
        service = CallResultService(writer=writer)

        with pytest.raises(ContactNotFoundError):
            await service.record(contact_id=99, reached=True)
