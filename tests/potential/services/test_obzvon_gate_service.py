"""ObzvonGateService roster fold + cache + fail-open (Task 5).

The per-contact fold→verdict is isolated by monkeypatching the module-level
compute_gate_verdict (slots-safe — the service has __slots__, so an instance
attribute override is impossible). build_candidate_row stays real on [] events.
"""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from fakeredis.aioredis import FakeRedis

from potential.models.list_page import ContactRow
from potential.repositories.redis_obzvon_lock import RedisObzvonLock
from potential.services.obzvon_gate_service import ObzvonGateService


def _contact(cid: int) -> ContactRow:
    return ContactRow(
        id=cid, name="x", pipeline_added_at=datetime(2026, 1, 1, tzinfo=UTC)
    )


@pytest.fixture
def make_service(monkeypatch):
    def factory(rows, verdicts):
        reader = AsyncMock()
        reader.get_page.return_value = rows
        events = AsyncMock()
        events.get_batch_for_contacts.return_value = {r.id: [] for r in rows}
        store = RedisObzvonLock(FakeRedis(decode_responses=True))
        svc = ObzvonGateService(reader=reader, events=events, lock_store=store)
        monkeypatch.setattr(
            "potential.services.obzvon_gate_service.compute_gate_verdict",
            lambda row, today: verdicts[row.id],
        )
        return svc, store

    return factory


async def test_empty_roster_unlocked(make_service) -> None:
    svc, store = make_service([], {})
    assert await svc.recompute(7) is False
    assert await store.get(7) is False


async def test_any_bad_contact_locks(make_service) -> None:
    rows = [_contact(1), _contact(2)]
    svc, store = make_service(rows, {1: "clean", 2: "overdue"})
    assert await svc.recompute(7) is True
    assert await store.get(7) is True


async def test_all_clean_unlocks(make_service) -> None:
    rows = [_contact(1), _contact(2)]
    svc, _store = make_service(rows, {1: "clean", 2: "clean"})
    assert await svc.recompute(7) is False


async def test_is_obzvon_locked_reads_cache_cold_is_unlocked(make_service) -> None:
    svc, _store = make_service([], {})
    assert await svc.is_obzvon_locked(7) is False  # cold cache → unlocked


async def test_is_obzvon_locked_reads_cache_warm_is_locked(make_service) -> None:
    svc, store = make_service([], {})
    await store.set(7, True)  # roster previously folded to locked
    assert await svc.is_obzvon_locked(7) is True  # warm cache → blocks the UI


async def test_corrupt_contact_is_skipped_not_wedged(make_service, monkeypatch) -> None:
    # A single corrupt-payload contact (build_candidate_row raises ValueError/
    # KeyError) must NOT propagate out of recompute. If it did, set() would never
    # run and a locked flag would freeze forever (trainee fixes roster but the
    # gate never clears). The bad row is skipped (mirrors the list), the clean
    # roster decides, and the flag is refreshed so the lock can clear.
    rows = [_contact(1), _contact(2)]
    svc, store = make_service(rows, {1: "clean", 2: "clean"})

    def fold(contact, events, *, now):
        if contact.id == 2:
            raise ValueError("corrupt stage-date payload")
        return contact  # stubbed compute_gate_verdict only reads row.id

    monkeypatch.setattr(
        "potential.services.obzvon_gate_service.build_candidate_row", fold
    )
    await store.set(7, True)  # previously locked
    assert await svc.recompute(7) is False  # corrupt skipped, clean roster unlocks
    assert await store.get(7) is False  # flag refreshed — NOT wedged at True


async def test_recompute_failure_is_fail_open(make_service) -> None:
    svc, store = make_service([], {})
    await store.set(7, True)  # previous flag
    svc._reader.get_page.side_effect = ConnectionError("db down")
    result = await svc.recompute(7)  # fail-open: keep previous flag, do NOT crash
    assert result is True
    assert await store.get(7) is True
