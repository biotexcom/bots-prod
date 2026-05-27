"""S55 bugfix 4 — treatment extension overwrites text, not concatenates.
S55 bugfix 5 — surrogate_donor WAITING_DONOR_VERDICT only when doctor_2nd scheduled."""

from __future__ import annotations

from datetime import datetime

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackBStageKind, TrackStateKind
from potential.services.track_state.analysis import compute_track_b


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


class TestTreatmentExtensionOverwrite:
    def _base_events(self) -> list[CandidateEvent]:
        return [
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
                    "full_ru": "Антибиотики 7 дней",
                    "full_uz": "Antibiotik 7 kun",
                },
                created_at=datetime(2026, 4, 11),
            ),
        ]

    def test_single_extension_overwrites(self) -> None:
        events = [*self._base_events(),
            _ev(
                5,
                EventType.ACTION_EXTENDED,
                {
                    "previous_event_id": 4,
                    "new_end_date": "2026-05-15",
                    "full_ru": "Массаж + ванна",
                    "full_uz": "Massaj + vanna",
                },
                created_at=datetime(2026, 5, 1),
            ),
        ]
        result = compute_track_b(
            events, now=datetime(2026, 5, 2).date(), program_type="surrogate_mother"
        )
        assert result.full_ru == "Массаж + ванна"
        assert result.full_uz == "Massaj + vanna"
        assert "Антибиотики" not in result.full_ru

    def test_two_extensions_last_wins(self) -> None:
        events = [*self._base_events(),
            _ev(
                5,
                EventType.ACTION_EXTENDED,
                {
                    "previous_event_id": 4,
                    "new_end_date": "2026-05-15",
                    "full_ru": "Массаж",
                    "full_uz": "Massaj",
                },
                created_at=datetime(2026, 5, 1),
            ),
            _ev(
                6,
                EventType.ACTION_EXTENDED,
                {
                    "previous_event_id": 5,
                    "new_end_date": "2026-05-30",
                    "full_ru": "Физиотерапия",
                    "full_uz": "Fizioterapiya",
                },
                created_at=datetime(2026, 5, 15),
            ),
        ]
        result = compute_track_b(
            events, now=datetime(2026, 5, 16).date(), program_type="surrogate_mother"
        )
        assert result.full_ru == "Физиотерапия"
        assert "Массаж" not in result.full_ru


class TestSurrogateDonorVerdictTiming:
    def _analysis_events(self) -> list[CandidateEvent]:
        return [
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
        ]

    def test_surrogate_donor_no_doctor_2nd_is_closed_success(self) -> None:
        """analysis_result ok + NO doctor_2nd → CLOSED_SUCCESS."""
        events = [*self._analysis_events(),
            _ev(
                10,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "doctor_1st",
                    "scheduled_date": "2026-04-15",
                },
                created_at=datetime(2026, 4, 11),
            ),
            _ev(
                11,
                EventType.ANALYSIS_RESULT,
                {
                    "previous_event_id": 2,
                    "verdict": "ok",
                },
                created_at=datetime(2026, 4, 15),
            ),
        ]
        result = compute_track_b(
            events, now=datetime(2026, 4, 16).date(), program_type="surrogate_donor"
        )
        assert result.kind == TrackStateKind.CLOSED_SUCCESS
        assert result.doctor_2nd_kind == TrackBStageKind.EMPTY

    def test_surrogate_donor_with_doctor_2nd_is_waiting(self) -> None:
        """analysis_result ok + doctor_2nd scheduled → WAITING_DONOR_VERDICT."""
        events = [*self._analysis_events(),
            _ev(
                10,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "doctor_1st",
                    "scheduled_date": "2026-04-15",
                },
                created_at=datetime(2026, 4, 11),
            ),
            _ev(
                11,
                EventType.ANALYSIS_RESULT,
                {
                    "previous_event_id": 2,
                    "verdict": "ok",
                },
                created_at=datetime(2026, 4, 15),
            ),
            _ev(
                12,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "doctor_2nd",
                    "scheduled_date": "2026-04-25",
                },
                created_at=datetime(2026, 4, 16),
            ),
        ]
        result = compute_track_b(
            events, now=datetime(2026, 4, 17).date(), program_type="surrogate_donor"
        )
        assert result.kind == TrackStateKind.WAITING_DONOR_VERDICT
        assert result.doctor_2nd_kind == TrackBStageKind.ACTIVE

    def test_non_surrogate_donor_ok_is_closed_success(self) -> None:
        """Non-surrogate_donor + analysis_result ok → CLOSED_SUCCESS (unchanged)."""
        events = [*self._analysis_events(),
            _ev(
                10,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "doctor_1st",
                    "scheduled_date": "2026-04-15",
                },
                created_at=datetime(2026, 4, 11),
            ),
            _ev(
                11,
                EventType.ANALYSIS_RESULT,
                {
                    "previous_event_id": 2,
                    "verdict": "ok",
                },
                created_at=datetime(2026, 4, 15),
            ),
        ]
        result = compute_track_b(
            events, now=datetime(2026, 4, 16).date(), program_type="surrogate_mother"
        )
        assert result.kind == TrackStateKind.CLOSED_SUCCESS
