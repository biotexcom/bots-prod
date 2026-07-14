"""Deploy-day zero-change drift-lock (Grill-5): legacy doctor histories fold to
the SAME states after the SENT_TO_DOCTOR branch was added. Written GREEN by
construction — it pins the legacy behaviour against a future accidental change."""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from apps.potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd

_NOW = date(2026, 7, 20)


def _ev(et: EventType, payload: dict[str, object], *, ev_id: int) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id, contact_id=100, event_type=et, payload=payload,
        created_at=datetime(2026, 7, 10, tzinfo=UTC), created_by=1,
    )


def _doctor_1st_history(verdict: str) -> list[CandidateEvent]:
    return [
        _ev(EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-07-12"}, ev_id=1),
        _ev(EventType.ANALYSIS_RESULT,
            {"previous_event_id": 1, "verdict": verdict}, ev_id=2),
    ]


def test_legacy_doctor_1st_ok_unchanged() -> None:
    state = compute_doctor_1st(_doctor_1st_history("ok"), now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.verdict == "ok"
    assert state.awaiting_conclusion is False  # legacy path never sets it


def test_legacy_doctor_1st_treatment_needed_unchanged() -> None:
    state = compute_doctor_1st(_doctor_1st_history("treatment_needed"), now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.verdict == "treatment_needed"


def test_legacy_doctor_1st_rejected_unchanged() -> None:
    state = compute_doctor_1st(_doctor_1st_history("rejected"), now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert state.verdict == "rejected"


def test_legacy_doctor_2nd_ok_unchanged() -> None:
    events = [
        _ev(EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-12"}, ev_id=1),
        _ev(EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 1, "verdict": "ok"}, ev_id=2),
    ]
    state = compute_doctor_2nd(events, now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.awaiting_conclusion is False
