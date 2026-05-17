"""S32: compute_track_b per-stage independent kinds."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackBStageKind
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


def test_analyses_and_treatment_active_simultaneously():
    """S32: stages are independent — 🧪 active + 🤒 active at the same time."""
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-10",
                "short_ru": "доксициклин",
                "short_uz": "doksitsiklin",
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


def test_analyses_closed_success_after_submit():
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


def test_doctor_1st_active_after_submit():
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
    assert state.doctor_1st_kind == TrackBStageKind.ACTIVE


def test_doctor_1st_closed_ok():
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


def test_doctor_1st_rejected():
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
                "short_ru": "ИМТ",
                "short_uz": "IMT",
                "full_ru": "Поликистоз.",
                "full_uz": "Polikistoz.",
            },
            when=datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 15))
    assert state.doctor_1st_kind == TrackBStageKind.CLOSED_NEGATIVE


def test_treatment_activated_by_verdict_treatment_needed():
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
                "short_ru": "лечение",
                "short_uz": "davolash",
                "full_ru": "Хламидиоз.",
                "full_uz": "Xlamidioz.",
            },
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 15))
    assert state.doctor_1st_kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.treatment_kind == TrackBStageKind.ACTIVE


def test_treatment_closed_not_treated():
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-10",
                "short_ru": "лечение",
                "short_uz": "davolash",
                "full_ru": "Хламидиоз.",
                "full_uz": "Xlamidioz.",
            },
        ),
        _ev(
            2,
            EventType.ACTION_CANCELLED,
            {
                "reason_code": "not_treated",
                "short_ru": "бросила",
                "short_uz": "tashladi",
                "full_ru": "Бросила.",
                "full_uz": "Tashladi.",
            },
            when=datetime(2026, 6, 15, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(events, now=date(2026, 6, 15))
    assert state.treatment_kind == TrackBStageKind.CLOSED_NEGATIVE


def test_donor_2nd_active_after_ok_verdict_surrogate_donor():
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
    state = compute_track_b(
        events, now=date(2026, 5, 15), program_type="surrogate_donor"
    )
    assert state.doctor_1st_kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.doctor_2nd_kind == TrackBStageKind.ACTIVE


def test_donor_2nd_closed_ok():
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


def test_donor_2nd_closed_rejected():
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
                "short_ru": "гормоны",
                "short_uz": "gormonlar",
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


def test_analyses_reentry_after_closed():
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


def test_analyses_no_show_closes_negative():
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
                "short_ru": "не пришла",
                "short_uz": "kelmadi",
                "full_ru": "Не пришла.",
                "full_uz": "Kelmadi.",
            },
            when=datetime(2026, 5, 12, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 12))
    assert state.analyses_kind == TrackBStageKind.CLOSED_NEGATIVE


def test_new_analysis_does_not_reset_treatment():
    """Bug 2: new analysis cycle must NOT clear active treatment."""
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-06-10",
                "short_ru": "лечение",
                "short_uz": "davolash",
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


def test_empty_events_all_stages_empty():
    state = compute_track_b([], now=date(2026, 5, 15))
    assert state.analyses_kind == TrackBStageKind.EMPTY
    assert state.doctor_1st_kind == TrackBStageKind.EMPTY
    assert state.treatment_kind == TrackBStageKind.EMPTY
    assert state.doctor_2nd_kind == TrackBStageKind.EMPTY
