"""tests/potential/services/track_state/test_compute_treatment.py"""

from __future__ import annotations

from datetime import UTC, date, datetime

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackBStageKind
from potential.services.track_state.compute_treatment import compute_treatment

_NOW = date(2026, 6, 20)


def _ev(event_type, payload, *, ev_id=1, created_at=None):
    return CandidateEvent(
        id=ev_id,
        contact_id=100,
        event_type=event_type,
        payload=payload,
        created_at=created_at or datetime(2026, 6, 10, tzinfo=UTC),
        created_by=1,
    )


def test_no_events_returns_empty():
    assert compute_treatment([], now=_NOW).kind == TrackBStageKind.EMPTY


def test_treatment_scheduled():
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-24",
                "short_ru": "Антибиотики",
                "short_uz": "Antibiotiklar",
                "full_ru": "Антибиотики 2 недели",
                "full_uz": "2 hafta antibiotiklar",
            },
        ),
    ]
    result = compute_treatment(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.treatment_end_date == date(2026, 6, 24)
    assert result.short_ru == "Антибиотики"
    assert result.full_ru == "Антибиотики 2 недели"


def test_treatment_extended_overwrites():
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-24",
                "short_ru": "Антибиотики",
                "full_ru": "Антибиотики 2 недели",
            },
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_end_date": "2026-09-20",
                "short_ru": "Кальций",
                "full_ru": "Кальций 3 месяца",
            },
            ev_id=2,
        ),
    ]
    result = compute_treatment(events, now=_NOW)
    assert result.treatment_end_date == date(2026, 9, 20)
    assert result.short_ru == "Кальций"
    assert result.full_ru == "Кальций 3 месяца"
    assert result.extension_count == 1


def test_treatment_cancelled():
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-24", "short_ru": "X"},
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


def test_treatment_completed():
    """🟢 Готова → CLOSED_SUCCESS. Accordion preserves description."""
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-24",
                "short_ru": "Антибиотики",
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


def test_treatment_completed_with_completion_date():
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-24",
                "short_ru": "Антибиотики",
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


def test_ignores_non_treatment_events():
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
        )
    ]
    assert compute_treatment(events, now=_NOW).kind == TrackBStageKind.EMPTY


def test_cycle_reset_after_closed():
    """New ACTION_SCHEDULED(kind=analysis) resets the whole track_b cycle."""
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-24", "short_ru": "X"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_CANCELLED, {"reason_code": "treatment_completed"}, ev_id=2
        ),
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-07-01"},
            ev_id=3,
        ),
    ]
    result = compute_treatment(events, now=_NOW)
    assert result.kind == TrackBStageKind.EMPTY
