"""S2: compute_track_b always returns EMPTY."""

from datetime import date

from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState
from potential.services.track_state.analysis import compute_track_b


def test_empty_returns_empty() -> None:
    assert compute_track_b([], now=date(2026, 4, 21)) == AnalysisTrackState(
        kind=TrackStateKind.EMPTY,
    )
