"""Pure history-view helpers — session segmentation + visibility."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from hypothesis import given
from hypothesis import strategies as st

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.services.history_view import (
    build_session_segments,
    is_history_visible,
)


def _ev(
    eid: int,
    etype: EventType,
    ts: datetime,
    by: int = 1,
    payload: dict[str, Any] | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=42,
        event_type=etype,
        payload=payload or {},
        created_at=ts,
        created_by=by,
    )


# ---- is_history_visible -----------------------------------------------------


def test_is_history_visible_false_for_empty() -> None:
    assert is_history_visible([]) is False


def test_is_history_visible_false_when_only_added_to_pipeline() -> None:
    events = [_ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 1, 1))]
    assert is_history_visible(events) is False


def test_is_history_visible_true_when_any_other_event() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 1, 1)),
        _ev(2, EventType.ACTION_SCHEDULED, datetime(2026, 1, 5)),
    ]
    assert is_history_visible(events) is True


# ---- build_session_segments --------------------------------------------------


def test_empty_events_returns_empty() -> None:
    assert build_session_segments([], current_telegram_id=1) == []


def test_single_added_to_pipeline_one_open_session() -> None:
    events = [_ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 1, 1), by=10)]
    segs = build_session_segments(events, current_telegram_id=10)
    assert len(segs) == 1
    assert segs[0].trainee_telegram_id == 10
    assert segs[0].end_event_id is None
    assert segs[0].is_synthetic is False
    assert segs[0].events[0].id == 1


def test_returned_to_queue_closes_session() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 1, 1), by=10),
        _ev(2, EventType.ACTION_SCHEDULED, datetime(2026, 1, 5), by=10),
        _ev(3, EventType.CONTACT_RETURNED_TO_QUEUE, datetime(2026, 2, 1), by=10),
    ]
    segs = build_session_segments(events, current_telegram_id=10)
    assert len(segs) == 1
    assert segs[0].end_event_id == 3
    assert segs[0].end_at == datetime(2026, 2, 1)


def test_two_trainees_two_sessions() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 1, 1), by=10),
        _ev(2, EventType.CONTACT_RETURNED_TO_QUEUE, datetime(2026, 2, 1), by=10),
        _ev(3, EventType.ADDED_TO_PIPELINE, datetime(2026, 3, 1), by=20),
    ]
    segs = build_session_segments(events, current_telegram_id=20)
    assert len(segs) == 2
    assert segs[0].trainee_telegram_id == 10
    assert segs[0].end_event_id == 2
    assert segs[1].trainee_telegram_id == 20
    assert segs[1].end_event_id is None


def test_pm_s7_5_synthetic_head_when_first_event_is_not_added_to_pipeline() -> None:
    events = [_ev(1, EventType.ACTION_SCHEDULED, datetime(2026, 1, 5), by=10)]
    segs = build_session_segments(events, current_telegram_id=10)
    assert len(segs) == 1
    assert segs[0].is_synthetic is True


def test_archive_closes_session() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 1, 1), by=10),
        _ev(2, EventType.CONTACT_ARCHIVED, datetime(2026, 2, 1), by=10),
    ]
    segs = build_session_segments(events, current_telegram_id=10)
    assert len(segs) == 1
    assert segs[0].end_event_id == 2


def test_joined_program_closes_session() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 1, 1), by=10),
        _ev(2, EventType.CONTACT_JOINED_PROGRAM, datetime(2026, 2, 1), by=10),
    ]
    segs = build_session_segments(events, current_telegram_id=10)
    assert len(segs) == 1
    assert segs[0].end_event_id == 2


def test_not_joined_closes_session() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 1, 1), by=10),
        _ev(2, EventType.CONTACT_NOT_JOINED_PROGRAM, datetime(2026, 2, 1), by=10),
    ]
    segs = build_session_segments(events, current_telegram_id=10)
    assert len(segs) == 1
    assert segs[0].end_event_id == 2


# ---- Hypothesis property ---------------------------------------------------


@given(st.lists(st.sampled_from(list(EventType)), min_size=1, max_size=20))
def test_property_every_event_belongs_to_exactly_one_session(
    types: list[EventType],
) -> None:
    """Every event must belong to exactly one session — partition invariant."""
    events = [
        _ev(i + 1, t, datetime(2026, 1, i + 1), by=10) for i, t in enumerate(types)
    ]
    segs = build_session_segments(events, current_telegram_id=10)
    flat_event_ids = [e.id for s in segs for e in s.events]
    assert sorted(flat_event_ids) == [e.id for e in events]
    assert len(flat_event_ids) == len(set(flat_event_ids))
