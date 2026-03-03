"""Tests for BatchService — circular cursor + trainee spread."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.errors import BatchExhaustedError
from call_bot.models.contact import Contact
from call_bot.services.batch_service import BatchService


def _make_contact(contact_id: int, phone: str) -> Contact:
    now = datetime.now(UTC)
    return Contact(id=contact_id, phone=phone, created_at=now, updated_at=now)


class TestGetBatch:
    @pytest.mark.asyncio
    async def test_returns_contacts_after_cursor(self) -> None:
        reader = AsyncMock()
        reader.get_batch_after.return_value = [
            _make_contact(11, "+79001111111"),
            _make_contact(12, "+79002222222"),
        ]
        service = BatchService(reader=reader)

        result = await service.get_batch(last_contact_id=10)

        assert len(result) == 2
        assert result[0].id == 11
        reader.get_batch_after.assert_awaited_once_with(after_id=10, count=10)

    @pytest.mark.asyncio
    async def test_starts_from_zero_when_no_cursor(self) -> None:
        reader = AsyncMock()
        reader.get_batch_after.return_value = [_make_contact(1, "+79001111111")]
        service = BatchService(reader=reader)

        await service.get_batch(last_contact_id=None)

        reader.get_batch_after.assert_awaited_once_with(after_id=0, count=10)

    @pytest.mark.asyncio
    async def test_wraps_around_when_cursor_at_end(self) -> None:
        reader = AsyncMock()
        reader.get_batch_after.side_effect = [
            [],  # cursor at end — no more contacts
            [_make_contact(1, "+79001111111")],  # wrap to beginning
        ]
        service = BatchService(reader=reader)

        result = await service.get_batch(last_contact_id=99999)

        assert len(result) == 1
        assert result[0].id == 1
        assert reader.get_batch_after.await_count == 2

    @pytest.mark.asyncio
    async def test_raises_exhausted_when_no_contacts_at_all(self) -> None:
        reader = AsyncMock()
        reader.get_batch_after.return_value = []
        service = BatchService(reader=reader)

        with pytest.raises(BatchExhaustedError):
            await service.get_batch(last_contact_id=None)

    @pytest.mark.asyncio
    async def test_raises_exhausted_on_wrap_when_still_empty(self) -> None:
        reader = AsyncMock()
        reader.get_batch_after.return_value = []
        service = BatchService(reader=reader)

        with pytest.raises(BatchExhaustedError):
            await service.get_batch(last_contact_id=100)


class TestCalcStartPosition:
    @pytest.mark.asyncio
    async def test_first_manager_starts_at_zero(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 1000
        reader.get_id_at_offset.return_value = 1
        service = BatchService(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(0)
        assert result == 1

    @pytest.mark.asyncio
    async def test_second_manager_starts_at_third(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 900
        reader.get_id_at_offset.return_value = 301
        service = BatchService(reader=reader)

        result = await service.calc_start_position(manager_index=1, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(300)
        assert result == 301

    @pytest.mark.asyncio
    async def test_returns_zero_when_no_contacts(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 0
        service = BatchService(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=3)

        assert result == 0
        reader.get_id_at_offset.assert_not_awaited()
