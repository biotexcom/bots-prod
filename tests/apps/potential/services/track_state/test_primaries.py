"""compute_primaries — the cycle's PRIMARIES boundary (primary-and-transition
§4.2). One cycle, ONE set of primaries; the fold resets on ADDED_TO_PIPELINE."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from structlog.testing import capture_logs

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.primaries import compute_primaries


def _ev(
    event_id: int,
    event_type: EventType,
    payload: dict[str, Any] | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=event_id,
        contact_id=1,
        event_type=event_type,
        payload=payload or {},
        created_at=datetime(2026, 8, 1, 10, tzinfo=UTC),
        created_by=8600100901,
    )


def _accept(
    event_id: int, send_id: int | str, accepted_on: str = "2026-08-01"
) -> CandidateEvent:
    return _ev(
        event_id,
        EventType.ANALYSIS_ACCEPTED,
        {"send_id": send_id, "panel_item": "hiv", "accepted_on": accepted_on},
    )


def test_no_accepts_means_the_boundary_is_open() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}),
        _ev(2, EventType.SENT_TO_LAB, {"send_id": 7}),
    ]

    state = compute_primaries(events)

    assert state.started is False
    assert state.accepted_send_ids == frozenset()
    assert state.last_accepted_send_id is None


def test_the_first_accept_closes_the_boundary() -> None:
    state = compute_primaries([_accept(1, 7)])

    assert state.started is True
    assert state.first_send_id == 7
    assert state.started_on == date(2026, 8, 1)
    assert state.accepted_send_ids == frozenset({7})


def test_a_second_round_joins_the_cycle_without_moving_the_first() -> None:
    state = compute_primaries([_accept(1, 7), _accept(2, 9)])

    assert state.first_send_id == 7
    assert state.last_accepted_send_id == 9
    assert state.accepted_send_ids == frozenset({7, 9})


def test_a_new_cycle_reopens_the_boundary() -> None:
    # Grill G3: a girl re-entering потенциальные starts with clean program
    # authority — the fold is cycle-scoped.
    events = [
        _accept(1, 7),
        _ev(2, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}),
    ]

    state = compute_primaries(events)

    assert state.started is False
    assert state.first_send_id is None
    assert state.started_on is None
    assert state.accepted_send_ids == frozenset()
    assert state.last_accepted_send_id is None


def test_a_new_cycle_then_a_new_accept_starts_fresh() -> None:
    events = [
        _accept(1, 7),
        _ev(2, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}),
        _accept(3, 11),
    ]

    assert compute_primaries(events).first_send_id == 11


def test_a_malformed_send_id_is_skipped_not_raised() -> None:
    with capture_logs() as logs:
        state = compute_primaries([_accept(1, "boom")])

    assert state.started is False
    assert any(e["event"] == "primaries_payload_malformed" for e in logs)


def test_a_malformed_date_still_closes_the_boundary() -> None:
    # C11: `started` keys on the send id, never on the date — a damaged
    # `accepted_on` must not leave the program wall open.
    state = compute_primaries([_accept(1, 7, accepted_on="not-a-date")])

    assert state.started is True
    assert state.started_on is None


def test_duplicate_accepts_of_one_send_count_once() -> None:
    state = compute_primaries([_accept(1, 7), _accept(2, 7)])

    assert state.accepted_send_ids == frozenset({7})
    assert state.last_accepted_send_id == 7
