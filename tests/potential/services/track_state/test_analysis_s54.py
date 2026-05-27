"""S54 — TREATMENT_COMPLETED fold sets kind=CLOSED_SUCCESS."""

from __future__ import annotations

from datetime import date, datetime

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import (
    EventType,
    ReasonCode,
    TrackBStageKind,
    TrackStateKind,
)
from potential.services.track_state.analysis import compute_track_b

_NOW = date(2026, 5, 27)


def _ev(
    event_id: int,
    event_type: EventType,
    payload: dict[str, object],
    *,
    created_at: datetime | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=event_id,
        contact_id=1,
        event_type=event_type,
        payload=payload,
        created_at=created_at or datetime(2026, 5, 1, 10, 0),
        created_by=100,
    )


class TestTreatmentCompletedFold:
    def test_treatment_completed_sets_closed_success(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "analysis",
                    "appointment_date": "2026-04-01",
                },
            ),
            _ev(
                2,
                EventType.ANALYSIS_SUBMITTED,
                {
                    "previous_event_id": 1,
                    "submitted_at": "2026-04-05",
                    "result_date": "2026-04-10",
                },
                created_at=datetime(2026, 4, 5),
            ),
            _ev(
                3,
                EventType.ANALYSIS_RESULT,
                {
                    "previous_event_id": 2,
                    "verdict": "treatment_needed",
                },
                created_at=datetime(2026, 4, 10),
            ),
            _ev(
                4,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "treatment",
                    "end_date": "2026-05-01",
                    "previous_event_id": 3,
                    "full_ru": "антибиотики",
                    "full_uz": "antibiotiklar",
                },
                created_at=datetime(2026, 4, 11),
            ),
            _ev(
                5,
                EventType.ACTION_CANCELLED,
                {
                    "reason_code": ReasonCode.TREATMENT_COMPLETED.value,
                    "full_ru": "завершено успешно",
                    "full_uz": "muvaffaqiyatli",
                },
                created_at=datetime(2026, 5, 1),
            ),
        ]
        state = compute_track_b(events, now=_NOW)
        assert state.kind == TrackStateKind.CLOSED_SUCCESS
        assert state.substage == "treatment_closed"
        assert state.closed_at == date(2026, 5, 1)
        assert state.treatment_kind == TrackBStageKind.CLOSED_SUCCESS

    def test_treatment_completed_has_closed_event_id(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "analysis",
                    "appointment_date": "2026-04-01",
                },
            ),
            _ev(
                2,
                EventType.ANALYSIS_SUBMITTED,
                {
                    "previous_event_id": 1,
                    "submitted_at": "2026-04-05",
                    "result_date": "2026-04-10",
                },
                created_at=datetime(2026, 4, 5),
            ),
            _ev(
                3,
                EventType.ANALYSIS_RESULT,
                {
                    "previous_event_id": 2,
                    "verdict": "treatment_needed",
                },
                created_at=datetime(2026, 4, 10),
            ),
            _ev(
                4,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "treatment",
                    "end_date": "2026-05-01",
                    "previous_event_id": 3,
                    "full_ru": "лечение",
                    "full_uz": "davolash",
                },
                created_at=datetime(2026, 4, 11),
            ),
            _ev(
                5,
                EventType.ACTION_CANCELLED,
                {
                    "reason_code": ReasonCode.TREATMENT_COMPLETED.value,
                    "full_ru": "ок",
                    "full_uz": "ok",
                },
                created_at=datetime(2026, 5, 1),
            ),
        ]
        state = compute_track_b(events, now=_NOW)
        assert state.closed_event_id == 5
