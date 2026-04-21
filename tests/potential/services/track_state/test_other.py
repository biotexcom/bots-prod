"""S2: compute_track_c always returns EMPTY."""

from datetime import date

from potential.models.enums import TrackStateKind
from potential.models.track_state import OtherTrackState
from potential.services.track_state.other import compute_track_c


def test_empty_returns_empty() -> None:
    assert compute_track_c([], now=date(2026, 4, 21)) == OtherTrackState(
        kind=TrackStateKind.EMPTY,
    )
