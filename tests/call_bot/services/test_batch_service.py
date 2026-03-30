"""Tests for BatchService — atomic assignment + reconciliation."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.errors import BatchExhaustedError, CallError
from call_bot.models.call_state import ContactState
from call_bot.models.contact import Contact
from call_bot.models.enums import CallResult
from call_bot.services.batch_service import BatchService


def _fake_contact(cid: int) -> Contact:
    now = datetime.now(UTC)
    return Contact(id=cid, phone=f"+9989000000{cid:02d}", created_at=now, updated_at=now)


def _make_service(
    *,
    reader: AsyncMock | None = None,
    call_marker: AsyncMock | None = None,
    assignment_releaser: AsyncMock | None = None,
    assignment_fetcher: AsyncMock | None = None,
    call_state: AsyncMock | None = None,
) -> BatchService:
    return BatchService(
        reader=reader or AsyncMock(),
        call_marker=call_marker or AsyncMock(),
        assignment_releaser=assignment_releaser or AsyncMock(),
        assignment_fetcher=assignment_fetcher or AsyncMock(),
        call_state=call_state or AsyncMock(),
    )


class TestGetBatch:
    async def test_assigns_contacts(self) -> None:
        reader = AsyncMock()
        reader.assign_batch.return_value = [
            _fake_contact(11),
            _fake_contact(12),
        ]
        service = _make_service(reader=reader)

        result = await service.get_batch(telegram_id=777, last_contact_id=10)

        assert len(result) == 2
        assert result[0].id == 11
        reader.assign_batch.assert_awaited_once_with(777, 10, 10)

    async def test_starts_from_zero_when_no_cursor(self) -> None:
        reader = AsyncMock()
        reader.assign_batch.return_value = [_fake_contact(1)]
        service = _make_service(reader=reader)

        await service.get_batch(telegram_id=777, last_contact_id=None)

        reader.assign_batch.assert_awaited_once_with(777, 10, 0)

    async def test_wraps_around(self) -> None:
        reader = AsyncMock()
        reader.assign_batch.side_effect = [
            [],  # cursor at end
            [_fake_contact(1)],  # wrap to beginning
        ]
        service = _make_service(reader=reader)

        result = await service.get_batch(telegram_id=777, last_contact_id=99999)

        assert len(result) == 1
        assert result[0].id == 1
        assert reader.assign_batch.await_count == 2

    async def test_raises_exhausted_when_empty(self) -> None:
        reader = AsyncMock()
        reader.assign_batch.return_value = []
        service = _make_service(reader=reader)

        with pytest.raises(BatchExhaustedError):
            await service.get_batch(telegram_id=777, last_contact_id=None)

    async def test_raises_exhausted_on_wrap_when_still_empty(self) -> None:
        reader = AsyncMock()
        reader.assign_batch.return_value = []
        service = _make_service(reader=reader)

        with pytest.raises(BatchExhaustedError):
            await service.get_batch(telegram_id=777, last_contact_id=100)


class TestCalcStartPosition:
    async def test_first_manager_starts_at_zero(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 1000
        reader.get_id_at_offset.return_value = 1
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(0)
        assert result == 1

    async def test_second_manager_starts_at_third(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 900
        reader.get_id_at_offset.return_value = 301
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=1, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(300)
        assert result == 301

    async def test_returns_zero_when_no_contacts(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 0
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=3)

        assert result == 0
        reader.get_id_at_offset.assert_not_awaited()

    async def test_returns_zero_when_no_managers(self) -> None:
        service = _make_service()

        result = await service.calc_start_position(manager_index=0, manager_count=0)

        assert result == 0


class TestReconcileAndRelease:
    async def test_marks_called_and_releases(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_ids.return_value = [10, 20, 30]

        call_state = AsyncMock()
        call_state.get_batch_states.return_value = {
            10: ContactState(result=CallResult.ANSWER, seconds_talk=15),
            20: ContactState(before_call_error=CallError.WRONG_PHONE),
            30: ContactState(result=CallResult.NOMONEY),
        }

        call_marker = AsyncMock()
        assignment_releaser = AsyncMock()
        assignment_releaser.release_assigned.return_value = 1  # NOMONEY contact released

        service = _make_service(
            call_marker=call_marker,
            assignment_releaser=assignment_releaser,
            assignment_fetcher=assignment_fetcher,
            call_state=call_state,
        )

        marked = await service.reconcile_and_release(telegram_id=777)

        assert marked == 2
        call_marker.mark_called_batch.assert_awaited_once()
        updates = call_marker.mark_called_batch.call_args[0][0]
        assert (10, "ANSWER") in updates
        assert (20, "WRONG_PHONE") in updates
        # NOMONEY excluded
        assert all(u[1] != "NOMONEY" for u in updates)
        assignment_releaser.release_assigned.assert_awaited_once_with(777)

    async def test_no_assigned_returns_zero(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_ids.return_value = []
        call_state = AsyncMock()

        service = _make_service(
            assignment_fetcher=assignment_fetcher,
            call_state=call_state,
        )

        result = await service.reconcile_and_release(telegram_id=777)

        assert result == 0
        call_state.get_batch_states.assert_not_awaited()

    async def test_no_results_skips_mark_called(self) -> None:
        """All assigned contacts have no call results — only release."""
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_ids.return_value = [10, 20]

        call_state = AsyncMock()
        call_state.get_batch_states.return_value = {
            10: ContactState(),  # no result
            20: ContactState(),  # no result
        }

        call_marker = AsyncMock()
        assignment_releaser = AsyncMock()
        assignment_releaser.release_assigned.return_value = 2

        service = _make_service(
            call_marker=call_marker,
            assignment_releaser=assignment_releaser,
            assignment_fetcher=assignment_fetcher,
            call_state=call_state,
        )

        marked = await service.reconcile_and_release(telegram_id=777)

        assert marked == 0
        call_marker.mark_called_batch.assert_not_awaited()
        assignment_releaser.release_assigned.assert_awaited_once_with(777)
