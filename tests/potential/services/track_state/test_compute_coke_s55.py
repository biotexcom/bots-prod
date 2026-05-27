"""S55 bugfix 1 — negative coke_total_days when stop_date < coke_start."""

from __future__ import annotations

from datetime import UTC, date, datetime

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.models.period_enums import CokeKind
from potential.services.track_state.period import compute_coke


def _ev(
    id_: int, event_type: EventType, payload: dict[str, object], days_offset: int = 0
) -> CandidateEvent:
    return CandidateEvent.model_validate(
        {
            "id": id_,
            "contact_id": 1,
            "event_type": event_type.value,
            "payload": payload,
            "created_at": datetime(2026, 5, 1 + days_offset, tzinfo=UTC),
            "created_by": 42,
        }
    )


class TestNegativeCokeTotalDays:
    def test_stopped_before_start_gives_zero(self) -> None:
        """stop_date < coke_start → coke_total_days == 0, not negative."""
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "coke_course",
                    "start_date": "2026-06-05",
                },
            ),
            _ev(
                2,
                EventType.ACTION_CANCELLED,
                {
                    "reason_code": "stopped_coke",
                    "stop_date": "2026-05-27",
                },
                days_offset=26,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 28))
        assert result.kind == CokeKind.STOPPED
        assert result.coke_total_days == 0

    def test_stopped_on_start_gives_one(self) -> None:
        """stop_date == coke_start → coke_total_days == 1."""
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "coke_course",
                    "start_date": "2026-05-01",
                },
            ),
            _ev(
                2,
                EventType.ACTION_CANCELLED,
                {
                    "reason_code": "stopped_coke",
                    "stop_date": "2026-05-01",
                },
                days_offset=0,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 2))
        assert result.kind == CokeKind.STOPPED
        assert result.coke_total_days == 1

    def test_finished_before_start_gives_zero(self) -> None:
        """Finished with closed_at < coke_start → coke_total_days == 0."""
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "coke_course",
                    "start_date": "2026-06-05",
                },
            ),
            _ev(
                2,
                EventType.ACTION_COMPLETED,
                {
                    "reason_code": "coke_course_finished",
                    "end_date": "2026-05-27",
                },
                days_offset=26,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 28))
        assert result.kind == CokeKind.FINISHED
        assert result.coke_total_days == 0
