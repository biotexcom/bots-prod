"""schedule→reschedule→verdict integration (design §5 — the ONE real risk).

Real AnalysisService + real folds wired over an in-memory event store. Locks
that a verdict written AFTER a reschedule still closes the stage — both (a)
chained to the NEW head (what verdict flows read from
card.doctor_*.scheduled_event_id) and (b) carrying the ORIGINAL schedule id
(stale FSM stash taken before a concurrent reschedule).
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path
from unittest.mock import AsyncMock

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackBStageKind
from potential.services.analysis_service import AnalysisService
from potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd

_NOW = date(2026, 6, 11)


class _EventStore:
    """In-memory EventWriter capturing appended events as CandidateEvents."""

    def __init__(self) -> None:
        self.events: list[CandidateEvent] = []

    async def append(
        self,
        *,
        contact_id: int,
        event_type: str,
        payload: dict[str, object],
        created_by: int,
    ) -> int:
        eid = len(self.events) + 1
        self.events.append(
            CandidateEvent(
                id=eid,
                contact_id=contact_id,
                event_type=EventType(event_type),
                payload=payload,
                created_at=datetime(2026, 6, 11, tzinfo=UTC),
                created_by=created_by,
            )
        )
        return eid


def _make() -> tuple[AnalysisService, _EventStore]:
    store = _EventStore()
    svc = AnalysisService(
        writer=store,  # type: ignore[arg-type]
        bulk=AsyncMock(),
        program_type_writer=AsyncMock(),
    )
    return svc, store


async def test_doctor_1st_verdict_closes_after_reschedule() -> None:
    svc, store = _make()
    await svc.save_doctor_1st_appointment(
        contact_id=1, telegram_id=9, scheduled_date=date(2026, 6, 10)
    )
    head = compute_doctor_1st(store.events, now=_NOW).scheduled_event_id
    assert head is not None
    await svc.reschedule_doctor(
        contact_id=1,
        telegram_id=9,
        previous_event_id=head,
        new_scheduled_date=date(2026, 6, 20),
        stage="doctor_1st",
        full_ru="Заболела",
        full_uz="Kasal bo'ldi",
    )
    # The fold moved the head — exactly what a fresh verdict flow reads.
    new_head = compute_doctor_1st(store.events, now=_NOW).scheduled_event_id
    assert new_head is not None and new_head != head
    await svc.record_verdict_ok(contact_id=1, telegram_id=9, previous_event_id=new_head)
    assert compute_doctor_1st(store.events, now=_NOW).kind == (
        TrackBStageKind.CLOSED_SUCCESS
    )


async def test_doctor_1st_verdict_with_stale_pre_reschedule_id_closes() -> None:
    svc, store = _make()
    original = await svc.save_doctor_1st_appointment(
        contact_id=1, telegram_id=9, scheduled_date=date(2026, 6, 10)
    )
    await svc.reschedule_doctor(
        contact_id=1,
        telegram_id=9,
        previous_event_id=original,
        new_scheduled_date=date(2026, 6, 20),
        stage="doctor_1st",
    )
    # Verdict stashed the ORIGINAL schedule id before the reschedule — closes.
    await svc.record_verdict_ok(contact_id=1, telegram_id=9, previous_event_id=original)
    assert compute_doctor_1st(store.events, now=_NOW).kind == (
        TrackBStageKind.CLOSED_SUCCESS
    )


async def test_doctor_2nd_verdict_closes_after_reschedule() -> None:
    svc, store = _make()
    await svc.save_doctor_2nd_appointment(
        contact_id=1, telegram_id=9, scheduled_date=date(2026, 7, 10)
    )
    head = compute_doctor_2nd(
        store.events, now=_NOW, program_type="surrogate_donor"
    ).scheduled_event_id
    assert head is not None
    await svc.reschedule_doctor(
        contact_id=1,
        telegram_id=9,
        previous_event_id=head,
        new_scheduled_date=date(2026, 7, 20),
        stage="doctor_2nd",
    )
    new_head = compute_doctor_2nd(
        store.events, now=_NOW, program_type="surrogate_donor"
    ).scheduled_event_id
    assert new_head is not None and new_head != head
    await svc.record_donor_verdict(
        contact_id=1,
        telegram_id=9,
        previous_event_id=new_head,
        verdict="ok",
        donor_expected_at=date(2026, 7, 21),
    )
    assert (
        compute_doctor_2nd(store.events, now=_NOW, program_type="surrogate_donor").kind
        == TrackBStageKind.CLOSED_SUCCESS
    )


async def test_doctor_2nd_verdict_with_stale_pre_reschedule_id_closes() -> None:
    svc, store = _make()
    original = await svc.save_doctor_2nd_appointment(
        contact_id=1, telegram_id=9, scheduled_date=date(2026, 7, 10)
    )
    await svc.reschedule_doctor(
        contact_id=1,
        telegram_id=9,
        previous_event_id=original,
        new_scheduled_date=date(2026, 7, 20),
        stage="doctor_2nd",
    )
    await svc.record_donor_verdict(
        contact_id=1,
        telegram_id=9,
        previous_event_id=original,
        verdict="rejected",
        donor_expected_at=date(2026, 7, 21),
        full_ru="X",
        full_uz="X",
    )
    state = compute_doctor_2nd(store.events, now=_NOW, program_type="surrogate_donor")
    assert state.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert state.donor_full_ru == "X"


async def test_closed_stage_exposes_no_head_for_stage2_guard() -> None:
    # The stage-2 race guard reads card.doctor_*.scheduled_event_id and writes
    # NOTHING when it is None — after a close the fold must expose None.
    svc, store = _make()
    eid = await svc.save_doctor_1st_appointment(
        contact_id=1, telegram_id=9, scheduled_date=date(2026, 6, 10)
    )
    await svc.record_verdict_ok(contact_id=1, telegram_id=9, previous_event_id=eid)
    assert compute_doctor_1st(store.events, now=_NOW).scheduled_event_id is None


def test_stage2_race_guard_writes_nothing_source_lock() -> None:
    # Drift-lock (source-grep per testing.md §27): the factory's stage-2
    # handler must WARN with cfg.no_active_event + state.clear() + return
    # BEFORE calling reschedule_doctor when the stage is no longer ACTIVE.
    src = (
        Path("potential/features/potential_pipeline/handlers/track_b")
        / "doctor_reschedule_flow.py"
    ).read_text()
    guard = src.index("if prev is None:")
    warn = src.index("cfg.no_active_event,")
    write = src.index("await rescheduler.reschedule_doctor(")
    assert guard < warn < write
