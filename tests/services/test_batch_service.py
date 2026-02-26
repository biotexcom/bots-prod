"""Tests for BatchService."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import BatchExhaustedError
from call_bot.models.contact import Contact
from call_bot.services.batch_service import BatchService


def _make_contact(contact_id: int, phone: str) -> Contact:
    """Create a Contact with minimal required fields."""
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    return Contact(id=contact_id, phone=phone, created_at=now, updated_at=now)


class TestGetBatch:
    @pytest.mark.asyncio
    async def test_returns_contacts(self) -> None:
        reader = AsyncMock()
        reader.get_batch.return_value = [
            _make_contact(1, "+79001111111"),
            _make_contact(2, "+79002222222"),
        ]
        service = BatchService(reader=reader)

        result = await service.get_batch()

        assert len(result) == 2
        assert result[0].id == 1
        reader.get_batch.assert_awaited_once_with(10)

    @pytest.mark.asyncio
    async def test_raises_batch_exhausted_when_empty(self) -> None:
        reader = AsyncMock()
        reader.get_batch.return_value = []
        service = BatchService(reader=reader)

        with pytest.raises(BatchExhaustedError):
            await service.get_batch()

    @pytest.mark.asyncio
    async def test_uses_batch_size_constant(self) -> None:
        reader = AsyncMock()
        reader.get_batch.return_value = [_make_contact(1, "+79001111111")]
        service = BatchService(reader=reader)

        await service.get_batch()

        from call_bot.common.constants import BATCH_SIZE

        reader.get_batch.assert_awaited_once_with(BATCH_SIZE)
