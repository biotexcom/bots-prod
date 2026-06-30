"""tests/potential/services/track_state/test_dif_flown.py"""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.features.potential_pipeline.render.track_d_line import (
    build_flight_line,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.track_state import DifTrackState
from apps.potential.services.track_state.dif import compute_track_d


def test_flown_event_sets_flight_phase() -> None:
    ev = CandidateEvent(
        id=1,
        contact_id=100,
        event_type=EventType.FLOWN,
        payload={},
        created_at=datetime(2026, 6, 25, tzinfo=UTC),
        created_by=1,
    )
    result = compute_track_d([ev])
    assert result.flight_phase == "flown"
    assert result.flight_date == date(2026, 6, 25)


def test_flown_renders_green() -> None:
    state = DifTrackState(flight_phase="flown", flight_date=date(2026, 6, 25))
    line = build_flight_line(state, date(2026, 6, 30))
    assert line is not None
    assert "🟢" in line.text
    assert "✈️" in line.text
