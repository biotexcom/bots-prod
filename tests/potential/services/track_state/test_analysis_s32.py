"""S32: compute_track_b per-stage independent kinds."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackBStageKind, TrackStateKind
from potential.services.track_state.analysis import compute_track_b


def _ev(
    event_id: int,
    event_type: EventType,
    payload: dict[str, Any],
    *,
    when: datetime | None = None,
) -> CandidateEvent:
    if when is None:
        when = datetime(2026, 5, 1, 10, tzinfo=UTC)
    return CandidateEvent.model_validate(
        {
            "id": event_id,
            "contact_id": 1,
            "event_type": event_type.value,
            "payload": payload,
            "created_at": when,
            "created_by": 8600100901,
        },
    )


def test_analyses_and_treatment_active_simultaneously() -> None:
    """S32: stages are independent — 🧪 active + 🤒 active at the same time."""
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-10",
                "full_ru": "Хламидиоз.",
                "full_uz": "Xlamidioz.",
            },
        ),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-25",
            },
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 15))
    assert state.analyses_kind == TrackBStageKind.ACTIVE
    assert state.treatment_kind == TrackBStageKind.ACTIVE


def test_analyses_closed_success_after_submit() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
            },
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 10))
    assert state.analyses_kind == TrackBStageKind.CLOSED_SUCCESS


def test_doctor_1st_stays_empty_after_submit() -> None:
    """S59 Bugfix 1: ANALYSIS_SUBMITTED must NOT auto-activate doctor_1st."""
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
            },
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 15))
    assert state.analyses_kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.doctor_1st_kind == TrackBStageKind.EMPTY


def test_doctor_1st_closed_ok() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
            },
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {
                "previous_event_id": 2,
                "verdict": "ok",
            },
            when=datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 15))
    assert state.doctor_1st_kind == TrackBStageKind.CLOSED_SUCCESS


def test_doctor_1st_rejected() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
            },
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {
                "previous_event_id": 2,
                "verdict": "rejected",
                "full_ru": "Поликистоз.",
                "full_uz": "Polikistoz.",
            },
            when=datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 15))
    assert state.doctor_1st_kind == TrackBStageKind.CLOSED_NEGATIVE


def test_treatment_activated_by_verdict_treatment_needed() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
            },
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {
                "previous_event_id": 2,
                "verdict": "treatment_needed",
            },
            when=datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-10",
                "full_ru": "Хламидиоз.",
                "full_uz": "Xlamidioz.",
            },
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 15))
    assert state.doctor_1st_kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.treatment_kind == TrackBStageKind.ACTIVE


def test_treatment_closed_not_treated() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-10",
                "full_ru": "Хламидиоз.",
                "full_uz": "Xlamidioz.",
            },
        ),
        _ev(
            2,
            EventType.ACTION_CANCELLED,
            {
                "reason_code": "not_treated",
                "full_ru": "Бросила.",
                "full_uz": "Tashladi.",
            },
            when=datetime(2026, 6, 15, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(events, now=date(2026, 6, 15))
    assert state.treatment_kind == TrackBStageKind.CLOSED_NEGATIVE


def test_donor_2nd_active_after_ok_verdict_surrogate_donor() -> None:
    """S55: doctor_2nd_kind is ACTIVE only when doctor_2nd is explicitly scheduled."""
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
            },
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {
                "previous_event_id": 2,
                "verdict": "ok",
            },
            when=datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "doctor_2nd",
                "scheduled_date": "2026-05-25",
            },
            when=datetime(2026, 5, 16, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events, now=date(2026, 5, 17), program_type="surrogate_donor"
    )
    assert state.doctor_1st_kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.doctor_2nd_kind == TrackBStageKind.ACTIVE


def test_donor_2nd_closed_ok() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
            },
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {
                "previous_event_id": 2,
                "verdict": "ok",
            },
            when=datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ANALYSIS_DONOR_RESULT,
            {
                "previous_event_id": 3,
                "verdict": "ok",
            },
            when=datetime(2026, 5, 20, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events, now=date(2026, 5, 20), program_type="surrogate_donor"
    )
    assert state.doctor_2nd_kind == TrackBStageKind.CLOSED_SUCCESS


def test_donor_2nd_closed_rejected() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
            },
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {
                "previous_event_id": 2,
                "verdict": "ok",
            },
            when=datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ANALYSIS_DONOR_RESULT,
            {
                "previous_event_id": 3,
                "verdict": "rejected",
                "full_ru": "Не прошла.",
                "full_uz": "O'tmadi.",
            },
            when=datetime(2026, 5, 20, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events, now=date(2026, 5, 20), program_type="surrogate_donor"
    )
    assert state.doctor_2nd_kind == TrackBStageKind.CLOSED_NEGATIVE


def test_analyses_reentry_after_closed() -> None:
    """CLOSED → new ACTION_SCHEDULED(kind=analysis) → ACTIVE again (re-entry)."""
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
            },
        ),
        _ev(
            3,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-06-01",
                "is_retake": True,
            },
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 20))
    assert state.analyses_kind == TrackBStageKind.ACTIVE
    assert state.is_retake is True


def test_analyses_no_show_closes_negative() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ACTION_CANCELLED,
            {
                "reason_code": "no_show",
                "full_ru": "Не пришла.",
                "full_uz": "Kelmadi.",
            },
            when=datetime(2026, 5, 12, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 12))
    assert state.analyses_kind == TrackBStageKind.CLOSED_NEGATIVE


def test_new_analysis_does_not_reset_treatment() -> None:
    """Bug 2: new analysis cycle must NOT clear active treatment."""
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-10",
                "full_ru": "Хламидиоз.",
                "full_uz": "Xlamidioz.",
            },
        ),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-25",
            },
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 15))
    assert state.treatment_kind == TrackBStageKind.ACTIVE
    assert state.analyses_kind == TrackBStageKind.ACTIVE


def test_submitted_state_has_closed_success_for_idle() -> None:
    """S59 Bugfix 2: ANALYSIS_SUBMITTED without treatment sets kind=CLOSED_SUCCESS,
    substage='appointment', closed_at, closed_event_id for idle_line rendering."""
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
            },
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 15))
    assert state.kind == TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "appointment"
    assert state.closed_at == date(2026, 5, 10)
    assert state.closed_event_id == 2


def test_submitted_with_active_treatment_keeps_treatment_state() -> None:
    """S59 Bugfix 2 regression: when treatment is active, ANALYSIS_SUBMITTED
    must NOT overwrite the state constructor (treatment-yielding path)."""
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-10",
                "full_ru": "Хламидиоз.",
                "full_uz": "Xlamidioz.",
            },
        ),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            3,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 2,
                "submitted_at": "2026-05-10",
            },
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 15))
    assert state.kind == TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_kind == TrackBStageKind.ACTIVE


def test_doctor_1st_active_when_explicitly_scheduled() -> None:
    """S59 Bugfix 1: explicit ACTION_SCHEDULED(kind=doctor_1st) still activates."""
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-05-10",
            },
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
            },
        ),
        _ev(
            3,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "doctor_1st",
                "scheduled_date": "2026-05-20",
            },
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 15))
    assert state.analyses_kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.doctor_1st_kind == TrackBStageKind.ACTIVE


def test_empty_events_all_stages_empty() -> None:
    state = compute_track_b([], now=date(2026, 5, 15))
    assert state.analyses_kind == TrackBStageKind.EMPTY
    assert state.doctor_1st_kind == TrackBStageKind.EMPTY
    assert state.treatment_kind == TrackBStageKind.EMPTY
    assert state.doctor_2nd_kind == TrackBStageKind.EMPTY
