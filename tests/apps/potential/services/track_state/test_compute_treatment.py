"""tests/potential/services/track_state/test_compute_treatment.py"""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.track_state.compute_treatment import compute_treatment

_NOW = date(2026, 6, 20)


def _ev(
    event_type: EventType,
    payload: dict[str, object],
    *,
    ev_id: int = 1,
    created_at: datetime | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=100,
        event_type=event_type,
        payload=payload,
        created_at=created_at or datetime(2026, 6, 10, tzinfo=UTC),
        created_by=1,
    )


def test_no_events_returns_empty() -> None:
    assert compute_treatment([], now=_NOW).kind == TrackBStageKind.EMPTY


def test_treatment_scheduled() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-24",
                "full_ru": "Антибиотики 2 недели",
                "full_uz": "2 hafta antibiotiklar",
            },
        ),
    ]
    result = compute_treatment(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.treatment_end_date == date(2026, 6, 24)
    assert result.full_ru == "Антибиотики 2 недели"


def test_treatment_extended_overwrites() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-24",
                "full_ru": "Антибиотики 2 недели",
            },
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_end_date": "2026-09-20",
                "full_ru": "Кальций 3 месяца",
            },
            ev_id=2,
        ),
    ]
    result = compute_treatment(events, now=_NOW)
    assert result.treatment_end_date == date(2026, 9, 20)
    assert result.full_ru == "Кальций 3 месяца"
    assert result.extension_count == 1


def test_treatment_cancelled() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-24", "full_ru": "X"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {
                "reason_code": "not_treated",
                "full_ru": "Бросила таблетки",
                "full_uz": "Tashladi",
            },
            ev_id=2,
            created_at=datetime(2026, 6, 20, tzinfo=UTC),
        ),
    ]
    result = compute_treatment(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert result.closed_at == date(2026, 6, 20)
    assert result.full_ru == "Бросила таблетки"


def test_treatment_completed() -> None:
    """🟢 Готова → CLOSED_SUCCESS. Accordion preserves description."""
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-24",
                "full_ru": "Антибиотики 2 недели",
            },
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {"reason_code": "treatment_completed"},
            ev_id=2,
            created_at=datetime(2026, 6, 24, tzinfo=UTC),
        ),
    ]
    result = compute_treatment(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.closed_at == date(2026, 6, 24)
    assert result.full_ru == "Антибиотики 2 недели"


def test_treatment_completed_with_completion_date() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-24",
                "full_ru": "Антибиотики 2 недели",
            },
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {
                "reason_code": "treatment_completed",
                "completion_date": "2026-07-01",
            },
            ev_id=2,
            created_at=datetime(2026, 6, 24, tzinfo=UTC),
        ),
    ]
    result = compute_treatment(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.closed_at == date(2026, 7, 1)


def test_ignores_non_treatment_events() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
        )
    ]
    assert compute_treatment(events, now=_NOW).kind == TrackBStageKind.EMPTY


def test_new_analysis_cycle_preserves_treatment() -> None:
    """S44: new analysis cycle does NOT reset active treatment (S36 independence)."""
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-24", "full_ru": "X"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-07-01"},
            ev_id=2,
        ),
    ]
    result = compute_treatment(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.treatment_end_date == date(2026, 6, 24)


def test_treatment_scheduled_event_id_set_on_schedule() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-20"},
            ev_id=10,
        ),
    ]
    state = compute_treatment(events, now=_NOW)
    assert state.kind == TrackBStageKind.ACTIVE
    assert state.scheduled_event_id == 10


def test_treatment_scheduled_event_id_survives_extension() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-20"},
            ev_id=10,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {"previous_event_id": 10, "new_end_date": "2026-06-25"},
            ev_id=11,
        ),
    ]
    state = compute_treatment(events, now=_NOW)
    # the ORIGINAL schedule id, mirrors monolith treatment_event_id
    assert state.scheduled_event_id == 10
    assert state.extension_count == 1


def test_not_treated_cancel_sets_closed_event_id() -> None:
    # Bug 5: closing event id recorded for the idle-line tie-break.
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-24"},
            ev_id=100,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {"reason_code": "not_treated", "cancel_date": "2026-06-15"},
            ev_id=300,
            created_at=datetime(2026, 6, 15, tzinfo=UTC),
        ),
    ]
    state = compute_treatment(events, now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert state.closed_event_id == 300


def test_treatment_completed_sets_closed_event_id() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-24"},
            ev_id=100,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {"reason_code": "treatment_completed", "completion_date": "2026-06-18"},
            ev_id=350,
            created_at=datetime(2026, 6, 18, tzinfo=UTC),
        ),
    ]
    state = compute_treatment(events, now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.closed_event_id == 350
