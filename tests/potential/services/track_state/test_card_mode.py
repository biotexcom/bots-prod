"""compute_card_mode -- one truth for the 5 render modes."""

from datetime import date, datetime

import pytest

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import (
    CardMode,
    EventType,
    FinalStatus,
    TrackStateKind,
)
from potential.models.period_enums import CokeKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)
from potential.services.track_state.card_mode import compute_card_mode
from potential.services.track_state.finality import FinalState

EMPTY_TRACKS = (
    PeriodState(),
    CokeState(),
    AnalysisTrackState(kind=TrackStateKind.EMPTY),
    OtherTrackState(kind=TrackStateKind.EMPTY),
)


def _ev(et: EventType) -> CandidateEvent:
    return CandidateEvent(
        id=1,
        contact_id=1,
        event_type=et,
        payload={},
        created_at=datetime(2026, 4, 21),
        created_by=None,
    )


def test_joined_final_beats_everything() -> None:
    final = FinalState(status=FinalStatus.JOINED, at=date(2026, 4, 21))
    assert compute_card_mode([], EMPTY_TRACKS, final) == CardMode.IN_PROGRAM


def test_rejected_event_interim_mode() -> None:
    events = [_ev(EventType.CONTACT_REJECTED)]
    assert compute_card_mode(events, EMPTY_TRACKS, None) == CardMode.REJECTED


def test_not_joined_returns_normal() -> None:
    events = [_ev(EventType.CONTACT_NOT_JOINED_PROGRAM)]
    assert compute_card_mode(events, EMPTY_TRACKS, None) == CardMode.NORMAL


def test_other_track_active_switches_to_other_active_mode() -> None:
    tracks = (
        PeriodState(),
        CokeState(),
        AnalysisTrackState(kind=TrackStateKind.EMPTY),
        OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE),
    )
    assert compute_card_mode([], tracks, None) == CardMode.OTHER_ACTIVE


def test_defaults_to_normal() -> None:
    assert compute_card_mode([], EMPTY_TRACKS, None) == CardMode.NORMAL


def test_closed_success_track_c_returns_normal() -> None:
    """S29 Bug #11: CLOSED_SUCCESS Track C must NOT return OTHER_ACTIVE."""
    tracks = (
        PeriodState(),
        CokeState(),
        AnalysisTrackState(kind=TrackStateKind.EMPTY),
        OtherTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            closed_at=date(2026, 5, 14),
        ),
    )
    assert compute_card_mode([], tracks, None) == CardMode.NORMAL


def test_closed_negative_track_c_returns_normal() -> None:
    """S29 Bug #11: CLOSED_NEGATIVE Track C must NOT return OTHER_ACTIVE."""
    tracks = (
        PeriodState(),
        CokeState(),
        AnalysisTrackState(kind=TrackStateKind.EMPTY),
        OtherTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 5, 14),
        ),
    )
    assert compute_card_mode([], tracks, None) == CardMode.NORMAL


@pytest.mark.parametrize("status", list(FinalStatus))
def test_all_final_statuses_map_to_exactly_one_mode(status: FinalStatus) -> None:
    final = FinalState(status=status, at=date(2026, 4, 21))
    mode = compute_card_mode([], EMPTY_TRACKS, final)
    assert mode in CardMode
