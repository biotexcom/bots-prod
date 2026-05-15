"""Tests for compute_is_fresh_cycle (Bug 10)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.services.track_state.fresh_cycle import compute_is_fresh_cycle


def _ev(
    event_id: int,
    event_type: EventType,
    payload: dict[str, Any],
    when: datetime,
) -> CandidateEvent:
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


def test_fresh_after_added_to_pipeline() -> None:
    events = [
        _ev(
            1,
            EventType.ADDED_TO_PIPELINE,
            {"disposition": "wants_program"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
    ]
    assert compute_is_fresh_cycle(events) is True


def test_not_fresh_after_action() -> None:
    events = [
        _ev(
            1,
            EventType.ADDED_TO_PIPELINE,
            {"disposition": "wants_program"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-14"},
            datetime(2026, 5, 2, 10, tzinfo=UTC),
        ),
    ]
    assert compute_is_fresh_cycle(events) is False


def test_fresh_again_after_return_and_readd() -> None:
    events = [
        _ev(
            1,
            EventType.ADDED_TO_PIPELINE,
            {"disposition": "wants_program"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.DIF_RESCHEDULED,
            {"new_date": "2026-05-14"},
            datetime(2026, 5, 2, 10, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.CONTACT_RETURNED_TO_QUEUE,
            {"reason_code": "returned", "short_ru": "вернулась", "short_uz": "qaytdi"},
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ADDED_TO_PIPELINE,
            {"disposition": "wants_program"},
            datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
    ]
    assert compute_is_fresh_cycle(events) is True


def test_not_fresh_when_no_events() -> None:
    assert compute_is_fresh_cycle([]) is False
