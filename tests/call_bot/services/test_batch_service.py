"""Tests for BatchService — atomic assignment + reconciliation."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.errors import BatchExhaustedError
from call_bot.models.contact import Contact
from call_bot.services.batch_service import BatchService
from libs.models.enums import ManagerRole
from libs.models.manager import Manager


def _fake_contact(cid: int) -> Contact:
    now = datetime.now(UTC)
    return Contact(
        id=cid, phone=f"+9989000000{cid:02d}", created_at=now, updated_at=now
    )


def _default_ad_pool_reader() -> AsyncMock:
    # Pre-AD4 behaviour for every legacy test: the manager IS a pool manager,
    # so the priority step runs exactly as before the gate existed.
    reader = AsyncMock()
    reader.get_ad_pool_sources.return_value = frozenset({"telegram_ad"})
    return reader


def _make_service(
    *,
    reader: AsyncMock | None = None,
    assignment_releaser: AsyncMock | None = None,
    assignment_fetcher: AsyncMock | None = None,
    call_state: AsyncMock | None = None,
    manager_reader: AsyncMock | None = None,
    ad_pool_reader: AsyncMock | None = None,
) -> BatchService:
    return BatchService(
        reader=reader or AsyncMock(),
        assignment_releaser=assignment_releaser or AsyncMock(),
        assignment_fetcher=assignment_fetcher or AsyncMock(),
        call_state=call_state or AsyncMock(),
        manager_reader=manager_reader or AsyncMock(),
        ad_pool_reader=ad_pool_reader or _default_ad_pool_reader(),
    )


class TestGetBatch:
    async def test_assigns_contacts(self) -> None:
        reader = AsyncMock()
        reader.assign_priority_batch.return_value = []
        reader.assign_batch.return_value = [
            _fake_contact(11),
            _fake_contact(12),
        ]
        service = _make_service(reader=reader)

        result = await service.get_batch(telegram_id=777, last_contact_id=10)

        assert len(result.contacts) == 2
        assert result.contacts[0].id == 11
        assert result.cursor == 12
        reader.assign_batch.assert_awaited_once_with(777, 10, 10)

    async def test_starts_from_zero_when_no_cursor(self) -> None:
        reader = AsyncMock()
        reader.assign_priority_batch.return_value = []
        reader.assign_batch.return_value = [_fake_contact(1)]
        service = _make_service(reader=reader)

        await service.get_batch(telegram_id=777, last_contact_id=None)

        reader.assign_batch.assert_awaited_once_with(777, 10, 0)

    async def test_wraps_around(self) -> None:
        reader = AsyncMock()
        reader.assign_priority_batch.return_value = []
        reader.assign_batch.side_effect = [
            [],  # cursor at end
            [_fake_contact(1)],  # wrap to beginning
        ]
        service = _make_service(reader=reader)

        result = await service.get_batch(telegram_id=777, last_contact_id=99999)

        assert len(result.contacts) == 1
        assert result.contacts[0].id == 1
        assert reader.assign_batch.await_count == 2

    async def test_raises_exhausted_when_empty(self) -> None:
        reader = AsyncMock()
        reader.assign_priority_batch.return_value = []
        reader.assign_batch.return_value = []
        service = _make_service(reader=reader)

        with pytest.raises(BatchExhaustedError):
            await service.get_batch(telegram_id=777, last_contact_id=None)

    async def test_raises_exhausted_on_wrap_when_still_empty(self) -> None:
        reader = AsyncMock()
        reader.assign_priority_batch.return_value = []
        reader.assign_batch.return_value = []
        service = _make_service(reader=reader)

        with pytest.raises(BatchExhaustedError):
            await service.get_batch(telegram_id=777, last_contact_id=100)

    async def test_no_wrap_when_cursor_is_zero(self) -> None:
        """last_contact_id=0: already from beginning, no wrap."""
        reader = AsyncMock()
        reader.assign_priority_batch.return_value = []
        reader.assign_batch.return_value = []
        service = _make_service(reader=reader)

        with pytest.raises(BatchExhaustedError):
            await service.get_batch(telegram_id=777, last_contact_id=0)

        # Only one call — no wrap-around since cursor is 0 (already at start)
        reader.assign_batch.assert_awaited_once_with(777, 10, 0)

    async def test_wrap_around_calls_with_zero(self) -> None:
        """Wrap-around explicitly passes after_id=0 to start from beginning."""
        reader = AsyncMock()
        reader.assign_priority_batch.return_value = []
        reader.assign_batch.side_effect = [
            [],  # first call at cursor
            [_fake_contact(5)],  # wrap to beginning
        ]
        service = _make_service(reader=reader)

        await service.get_batch(telegram_id=777, last_contact_id=50)

        calls = reader.assign_batch.call_args_list
        assert calls[0].args == (777, 10, 50)
        assert calls[1].args == (777, 10, 0)


class TestCalcStartPosition:
    async def test_first_manager_starts_before_first_contact(self) -> None:
        """First manager (index=0) gets offset 0 — returns start_id - 1 = 0."""
        reader = AsyncMock()
        reader.count_all.return_value = 1000
        reader.get_id_at_offset.return_value = 1
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(0)
        assert result == 0

    async def test_second_manager_starts_before_third_hundred(self) -> None:
        """Second manager (index=1) of 3: offset 300."""
        reader = AsyncMock()
        reader.count_all.return_value = 900
        reader.get_id_at_offset.return_value = 301
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=1, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(300)
        assert result == 300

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

    async def test_last_manager_starts_before_correct_offset(self) -> None:
        """Third manager (index=2) of 3: offset at 2/3."""
        reader = AsyncMock()
        reader.count_all.return_value = 900
        reader.get_id_at_offset.return_value = 601
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=2, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(600)
        assert result == 600

    async def test_single_manager_starts_before_first_contact(self) -> None:
        """One manager gets offset 0 (total // 1 * 0 = 0) — returns start_id - 1 = 0."""
        reader = AsyncMock()
        reader.count_all.return_value = 500
        reader.get_id_at_offset.return_value = 1
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=1)

        reader.get_id_at_offset.assert_awaited_once_with(0)
        assert result == 0

    async def test_no_managers_skips_db_calls(self) -> None:
        """manager_count=0 returns early without any DB calls."""
        reader = AsyncMock()
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=0)

        assert result == 0
        reader.count_all.assert_not_awaited()
        reader.get_id_at_offset.assert_not_awaited()


class TestResumeBatch:
    async def test_returns_existing_assigned(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_contacts.return_value = [
            _fake_contact(1),
            _fake_contact(2),
            _fake_contact(3),
        ]
        reader = AsyncMock()
        reader.assign_batch.return_value = [
            _fake_contact(11),
            _fake_contact(12),
            _fake_contact(13),
            _fake_contact(14),
            _fake_contact(15),
            _fake_contact(16),
            _fake_contact(17),
        ]
        service = _make_service(reader=reader, assignment_fetcher=assignment_fetcher)

        result = await service.resume_batch(telegram_id=777)

        assert result is not None
        assert len(result.contacts) == 10
        assert result.contacts[0].id == 1
        assert result.contacts[3].id == 11

    async def test_returns_none_when_no_assigned(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_contacts.return_value = []
        service = _make_service(assignment_fetcher=assignment_fetcher)

        result = await service.resume_batch(telegram_id=777)

        assert result is None

    async def test_no_topup_when_batch_full(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_contacts.return_value = [
            _fake_contact(i) for i in range(1, 11)
        ]
        reader = AsyncMock()
        service = _make_service(reader=reader, assignment_fetcher=assignment_fetcher)

        result = await service.resume_batch(telegram_id=777)

        assert result is not None
        assert len(result.contacts) == 10
        reader.assign_batch.assert_not_awaited()

    async def test_topup_wraps_around(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_contacts.return_value = [_fake_contact(999)]
        reader = AsyncMock()
        reader.assign_batch.side_effect = [[], [_fake_contact(1), _fake_contact(2)]]
        service = _make_service(reader=reader, assignment_fetcher=assignment_fetcher)

        result = await service.resume_batch(telegram_id=777)

        assert result is not None
        assert len(result.contacts) == 3


class TestReleaseAndGetBatch:
    async def test_releases_before_assigning(self) -> None:
        call_order: list[str] = []

        assignment_releaser = AsyncMock()

        async def mock_release(tid: int) -> int:
            call_order.append("release")
            return 3

        assignment_releaser.release_assigned.side_effect = mock_release

        reader = AsyncMock()
        reader.assign_priority_batch.return_value = []

        async def mock_assign(tid: int, count: int, after: int) -> list[Contact]:
            call_order.append("assign")
            return [_fake_contact(1)]

        reader.assign_batch.side_effect = mock_assign

        service = _make_service(reader=reader, assignment_releaser=assignment_releaser)

        result = await service.release_and_get_batch(
            telegram_id=777,
            last_contact_id=50,
        )

        assert call_order == ["release", "assign"]
        assert len(result.contacts) == 1


def _fake_manager(telegram_id: int, manager_id: int) -> Manager:
    return Manager(
        id=manager_id,
        telegram_id=telegram_id,
        pseudonym=f"Manager {manager_id}",
        real_name=None,
        role=ManagerRole.TRAINEE,
        is_active=True,
        created_at=datetime.now(UTC),
    )


class TestLoadBatch:
    async def test_resumes_existing(self) -> None:
        """resume_batch returns contacts -> returns them without get_batch."""
        assignment_fetcher = AsyncMock()
        existing = [_fake_contact(1), _fake_contact(2)]
        assignment_fetcher.get_assigned_contacts.return_value = existing
        reader = AsyncMock()
        reader.assign_batch.return_value = []

        service = _make_service(
            reader=reader,
            assignment_fetcher=assignment_fetcher,
        )

        result = await service.load_batch(telegram_id=777, last_contact_id=50)

        assert len(result.contacts) == 2
        assert result.contacts[0].id == 1

    async def test_gets_new_when_no_assigned(self) -> None:
        """resume_batch returns None, last_contact_id=50 -> calls get_batch(50)."""
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_contacts.return_value = []
        reader = AsyncMock()
        reader.assign_priority_batch.return_value = []
        reader.assign_batch.return_value = [_fake_contact(51), _fake_contact(52)]

        service = _make_service(
            reader=reader,
            assignment_fetcher=assignment_fetcher,
        )

        result = await service.load_batch(telegram_id=777, last_contact_id=50)

        assert len(result.contacts) == 2
        reader.assign_batch.assert_awaited_once_with(777, 10, 50)

    async def test_computes_start_position_for_new_trainee(self) -> None:
        """No assigned, no last_contact_id -> computes start position from managers."""
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_contacts.return_value = []
        reader = AsyncMock()
        reader.count_all.return_value = 100
        reader.get_id_at_offset.return_value = 1
        reader.assign_priority_batch.return_value = []
        reader.assign_batch.return_value = [_fake_contact(1)]
        manager_reader = AsyncMock()
        manager_reader.get_active_by_role.return_value = [
            _fake_manager(777, 1),
        ]

        service = _make_service(
            reader=reader,
            assignment_fetcher=assignment_fetcher,
            manager_reader=manager_reader,
        )

        result = await service.load_batch(telegram_id=777, last_contact_id=None)

        assert len(result.contacts) == 1
        manager_reader.get_active_by_role.assert_awaited_once_with(
            ManagerRole.TRAINEE,
        )

    async def test_raises_exhausted_when_no_contacts(self) -> None:
        """No assigned, get_batch raises -> BatchExhaustedError propagates."""
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_contacts.return_value = []
        reader = AsyncMock()
        reader.assign_priority_batch.return_value = []
        reader.assign_batch.return_value = []

        service = _make_service(
            reader=reader,
            assignment_fetcher=assignment_fetcher,
        )

        with pytest.raises(BatchExhaustedError):
            await service.load_batch(telegram_id=777, last_contact_id=50)
