"""S2 contract: compute_track_a always returns EMPTY. S4 extends."""

from datetime import date, datetime

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackStateKind
from potential.models.track_state import PeriodTrackState
from potential.services.track_state.period import compute_track_a


def _mk_event(event_type: EventType, payload: dict) -> CandidateEvent:
    return CandidateEvent(
        id=1,
        contact_id=1,
        event_type=event_type,
        payload=payload,
        created_at=datetime(2026, 4, 21),
        created_by=None,
    )


def test_empty_event_list_returns_empty() -> None:
    assert compute_track_a([], now=date(2026, 4, 21)) == PeriodTrackState(
        kind=TrackStateKind.EMPTY,
    )


def test_unrelated_events_return_empty() -> None:
    events = [_mk_event(EventType.ADDED_TO_PIPELINE, {})]
    state = compute_track_a(events, now=date(2026, 4, 21))
    assert state.kind == TrackStateKind.EMPTY
