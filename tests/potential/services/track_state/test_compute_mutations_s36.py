"""Mutation-killing tests for S36 compute functions.

Each test targets a specific mutation that would survive without it.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackBStageKind
from potential.services.track_state.compute_analyses import compute_analyses
from potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd
from potential.services.track_state.compute_treatment import compute_treatment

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


# -- compute_analyses: is_retake preserved through reschedule --
def test_analyses_is_retake_preserved_through_extension() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-10", "is_retake": True},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_appointment_date": "2026-06-20",
                "full_ru": "X",
                "full_uz": "Y",
            },
            ev_id=2,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.is_retake is True


# -- compute_analyses: appointment_date preserved in SUBMITTED --
def test_analyses_submitted_preserves_appointment_date() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-10"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-06-10"},
            ev_id=2,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.appointment_date == date(2026, 6, 10)


# -- compute_analyses: full_uz overwrite tested --
def test_analyses_reschedule_overwrites_full_uz() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-10"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_appointment_date": "2026-06-20",
                "full_ru": "Заболела",
                "full_uz": "Kasal",
            },
            ev_id=2,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.full_uz == "Kasal"


# -- compute_analyses: cancel closed_reason_code --
def test_analyses_cancel_sets_closed_reason_code() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-10"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {"reason_code": "no_show", "full_ru": "X", "full_uz": "Y"},
            ev_id=2,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.closed_reason_code == "no_show"


# -- compute_treatment: full_uz through extension --
def test_treatment_extended_preserves_full_uz() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-24",
                "full_ru": "A",
                "full_uz": "B",
            },
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_end_date": "2026-07-01",
                "full_ru": "C",
                "full_uz": "D",
            },
            ev_id=2,
        ),
    ]
    result = compute_treatment(events, now=_NOW)
    assert result.full_uz == "D"


# -- compute_treatment: closed_at set for treatment_completed --
def test_treatment_completed_sets_closed_at() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-24", "full_ru": "X"},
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
    assert result.closed_at == date(2026, 6, 24)


# -- compute_doctor_1st: scheduled_date preserved through verdict --
def test_doctor_1st_verdict_preserves_scheduled_date() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 1, "verdict": "ok"},
            ev_id=2,
            created_at=datetime(2026, 6, 10, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_1st(events, now=_NOW)
    assert result.scheduled_date == date(2026, 6, 10)


# -- compute_doctor_1st: closed_at for treatment_needed --
def test_doctor_1st_treatment_needed_sets_closed_at() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 1, "verdict": "treatment_needed"},
            ev_id=2,
            created_at=datetime(2026, 6, 10, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_1st(events, now=_NOW)
    assert result.closed_at == date(2026, 6, 10)


# -- compute_doctor_2nd: donor_full_uz in rejection --
def test_doctor_2nd_rejection_preserves_donor_full_uz() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_DONOR_RESULT,
            {
                "previous_event_id": 1,
                "verdict": "rejected",
                "full_ru": "Плохой",
                "full_uz": "Yomon",
                "donor_full_ru": "Причина",
                "donor_full_uz": "Sabab",
            },
            ev_id=2,
            created_at=datetime(2026, 7, 20, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_2nd(events, now=_NOW, program_type="surrogate_donor")
    assert result.donor_full_uz == "Sabab"


# -- compute_doctor_2nd: ok verdict sets donor_verdict_at --
def test_doctor_2nd_ok_sets_donor_verdict_at() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 1, "verdict": "ok"},
            ev_id=2,
            created_at=datetime(2026, 7, 20, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_2nd(events, now=_NOW, program_type="surrogate_donor")
    assert result.donor_verdict_at == date(2026, 7, 20)


# -- compute_analyses: wrong reason_code ignored --
def test_analyses_ignores_not_treated_cancel() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-10"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {"reason_code": "not_treated", "full_ru": "X"},
            ev_id=2,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE


# -- compute_treatment: S44 — analysis cycle preserves treatment --
def test_treatment_preserved_across_analysis_cycle() -> None:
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


# -- compute_doctor_2nd: program_type=None --
def test_doctor_2nd_none_program_type_still_shows_history() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
        ),
    ]
    result = compute_doctor_2nd(events, now=_NOW, program_type=None)
    assert result.kind == TrackBStageKind.ACTIVE
