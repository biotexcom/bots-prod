"""ObzvonGateService roster fold + cache + fail-open (Task 5).

The per-contact fold→verdict is isolated by monkeypatching the module-level
compute_gate_verdict (slots-safe — the service has __slots__, so an instance
attribute override is impossible). build_candidate_row stays real on [] events.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
from fakeredis.aioredis import FakeRedis

from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import (
    CardMode,
    EventType,
    PriorityGroup,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow, ContactRow
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.repositories.redis_obzvon_lock import RedisObzvonLock
from apps.potential.services.obzvon_gate_service import ObzvonGateService
from libs.core.timezone import TASHKENT


def _contact(cid: int) -> ContactRow:
    return ContactRow(
        id=cid, name="x", pipeline_added_at=datetime(2026, 1, 1, tzinfo=UTC)
    )


_MakeService = Callable[
    [list[ContactRow], dict[int, str]], tuple[ObzvonGateService, RedisObzvonLock]
]


@pytest.fixture
def make_service(monkeypatch: pytest.MonkeyPatch) -> _MakeService:
    def factory(
        rows: list[ContactRow], verdicts: dict[int, str]
    ) -> tuple[ObzvonGateService, RedisObzvonLock]:
        reader = AsyncMock()
        reader.get_page.return_value = rows
        events = AsyncMock()
        events.get_batch_for_contacts.return_value = {r.id: [] for r in rows}
        store = RedisObzvonLock(FakeRedis(decode_responses=True))
        svc = ObzvonGateService(reader=reader, events=events, lock_store=store)
        monkeypatch.setattr(
            "apps.potential.services.obzvon_gate_service.compute_gate_verdict",
            lambda row, today, entered_state_on: verdicts[row.id],
        )
        return svc, store

    return factory


async def test_empty_roster_unlocked(make_service: _MakeService) -> None:
    svc, store = make_service([], {})
    assert await svc.recompute(7) is False
    assert await store.get(7) is False


async def test_any_bad_contact_locks(make_service: _MakeService) -> None:
    rows = [_contact(1), _contact(2)]
    svc, store = make_service(rows, {1: "clean", 2: "overdue"})
    assert await svc.recompute(7) is True
    assert await store.get(7) is True


async def test_all_clean_unlocks(make_service: _MakeService) -> None:
    rows = [_contact(1), _contact(2)]
    svc, _store = make_service(rows, {1: "clean", 2: "clean"})
    assert await svc.recompute(7) is False


async def test_is_obzvon_locked_reads_cache_cold_is_unlocked(
    make_service: _MakeService,
) -> None:
    svc, _store = make_service([], {})
    assert await svc.is_obzvon_locked(7) is False  # cold cache → unlocked


async def test_is_obzvon_locked_reads_cache_warm_is_locked(
    make_service: _MakeService,
) -> None:
    svc, store = make_service([], {})
    await store.set(7, True)  # roster previously folded to locked
    assert await svc.is_obzvon_locked(7) is True  # warm cache → blocks the UI


async def test_corrupt_contact_is_skipped_not_wedged(
    make_service: _MakeService, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A single corrupt-payload contact (build_candidate_row raises ValueError/
    # KeyError) must NOT propagate out of recompute. If it did, set() would never
    # run and a locked flag would freeze forever (trainee fixes roster but the
    # gate never clears). The bad row is skipped (mirrors the list), the clean
    # roster decides, and the flag is refreshed so the lock can clear.
    rows = [_contact(1), _contact(2)]
    svc, store = make_service(rows, {1: "clean", 2: "clean"})

    def fold(contact: ContactRow, events: Any, *, now: Any) -> ContactRow:
        if contact.id == 2:
            raise ValueError("corrupt stage-date payload")
        return contact  # stubbed compute_gate_verdict only reads row.id

    monkeypatch.setattr(
        "apps.potential.services.obzvon_gate_service.build_candidate_row", fold
    )
    await store.set(7, True)  # previously locked
    assert await svc.recompute(7) is False  # corrupt skipped, clean roster unlocks
    assert await store.get(7) is False  # flag refreshed — NOT wedged at True


async def test_recompute_failure_is_fail_open(make_service: _MakeService) -> None:
    svc, store = make_service([], {})
    await store.set(7, True)  # previous flag
    cast(AsyncMock, svc._reader).get_page.side_effect = ConnectionError("db down")
    result = await svc.recompute(7)  # fail-open: keep previous flag, do NOT crash
    assert result is True
    assert await store.get(7) is True


# --- Real _verdict_for date path (un-patched compute_gate_verdict) -----------
# These exercise the latest-event → Tashkent-date → grace decision end-to-end:
# build_candidate_row is stubbed to a NEW-group row (so the verdict is governed
# purely by entered_state_on), but compute_gate_verdict runs for real.


def _fresh_event(cid: int, *, day: date) -> CandidateEvent:
    # ADDED_TO_PIPELINE on `day` 12:00 Tashkent → latest-event date == day.
    return CandidateEvent(
        id=cid * 10,
        contact_id=cid,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_at=datetime(day.year, day.month, day.day, 12, tzinfo=TASHKENT),
        created_by=1,
    )


def _new_group_row(contact: ContactRow) -> CandidateRow:
    """Minimal CandidateRow forced into the NEW priority group (fresh cycle)."""
    return CandidateRow(
        id=contact.id,
        name=contact.name,
        pipeline_added_at=contact.pipeline_added_at,
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        is_fresh_cycle=True,
        analyses=AnalysesState(),
        doctor_1st=Doctor1stState(),
        doctor_2nd=Doctor2ndState(),
        treatment=TreatmentState(),
    )


def _make_service_with_events(
    events_by_cid: dict[int, list[CandidateEvent]],
) -> tuple[ObzvonGateService, RedisObzvonLock]:
    reader = AsyncMock()
    reader.get_page.return_value = [_contact(cid) for cid in events_by_cid]
    events = AsyncMock()
    events.get_batch_for_contacts.return_value = events_by_cid
    store = RedisObzvonLock(FakeRedis(decode_responses=True))
    svc = ObzvonGateService(reader=reader, events=events, lock_store=store)
    return svc, store


async def test_latest_event_today_does_not_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A NEW-group girl whose only event is dated TODAY → grace → clean → unlocked.
    today = date(2026, 6, 9)
    monkeypatch.setattr(
        "apps.potential.services.obzvon_gate_service.business_today", lambda: today
    )
    monkeypatch.setattr(
        "apps.potential.services.obzvon_gate_service.build_candidate_row",
        lambda contact, ev, *, now: _new_group_row(contact),
    )
    svc, store = _make_service_with_events({1: [_fresh_event(1, day=today)]})
    assert await svc.recompute(7) is False
    assert await store.get(7) is False


async def test_latest_event_yesterday_locks(monkeypatch: pytest.MonkeyPatch) -> None:
    # Same NEW-group girl, but her latest event is YESTERDAY → fresh → locked.
    today = date(2026, 6, 9)
    yesterday = date(2026, 6, 8)
    monkeypatch.setattr(
        "apps.potential.services.obzvon_gate_service.business_today", lambda: today
    )
    monkeypatch.setattr(
        "apps.potential.services.obzvon_gate_service.build_candidate_row",
        lambda contact, ev, *, now: _new_group_row(contact),
    )
    svc, store = _make_service_with_events({1: [_fresh_event(1, day=yesterday)]})
    assert await svc.recompute(7) is True
    assert await store.get(7) is True


async def test_grace_keys_off_latest_event_not_earliest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Two events for one girl: an EARLIER one YESTERDAY, the LATEST one TODAY.
    # The grace keys off max(created_at) → today → clean → unlocked. If it read
    # the earliest (yesterday) she would be fresh → locked. Guards the
    # "latest-event, not earliest" semantics (max, not min) in _verdict_for.
    today = date(2026, 6, 9)
    yesterday = date(2026, 6, 8)
    monkeypatch.setattr(
        "apps.potential.services.obzvon_gate_service.business_today", lambda: today
    )
    monkeypatch.setattr(
        "apps.potential.services.obzvon_gate_service.build_candidate_row",
        lambda contact, ev, *, now: _new_group_row(contact),
    )
    svc, store = _make_service_with_events(
        {1: [_fresh_event(1, day=yesterday), _fresh_event(1, day=today)]}
    )
    assert await svc.recompute(7) is False  # latest is today → grace → unlocked
    assert await store.get(7) is False


async def test_grace_reads_tashkent_date_not_utc_date(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Event at 22:00 UTC on Jun 8 == 03:00 Tashkent on Jun 9. The grace must use
    # the Tashkent calendar date (Jun 9 = today → clean → unlocked), NOT the UTC
    # date (Jun 8 → fresh → would lock). Guards the .astimezone(TASHKENT)
    # conversion across the midnight boundary (timezone.md).
    today = date(2026, 6, 9)
    monkeypatch.setattr(
        "apps.potential.services.obzvon_gate_service.business_today", lambda: today
    )
    monkeypatch.setattr(
        "apps.potential.services.obzvon_gate_service.build_candidate_row",
        lambda contact, ev, *, now: _new_group_row(contact),
    )
    late_utc = CandidateEvent(
        id=10,
        contact_id=1,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_at=datetime(2026, 6, 8, 22, tzinfo=UTC),
        created_by=1,
    )
    svc, store = _make_service_with_events({1: [late_utc]})
    assert await svc.recompute(7) is False  # Tashkent date == today → grace
    assert await store.get(7) is False
