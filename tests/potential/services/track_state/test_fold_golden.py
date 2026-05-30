"""Golden test: fold_card_states == the inline list-service fold (no behaviour change).

The shared `fold_card_states` MUST produce byte-identical state objects to the
legacy inline fold (the 7 shared compute_* calls in `ListPageService.
_build_candidate_row` / `TraineeCardService.fetch_card`). This locks the
refactor: any divergence flips the test red.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import CardMode, EventType
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.services.track_state import (
    compute_card_mode,
    compute_coke,
    compute_finality,
    compute_period,
    compute_track_b,
    compute_track_c,
    compute_track_d,
)
from potential.services.track_state.finality import FinalState
from potential.services.track_state.fold import fold_card_states


def _ev(
    id_: int,
    event_type: EventType,
    payload: dict[str, object],
    days_offset: int = 0,
) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=event_type,
        payload=payload,
        created_at=datetime(2026, 5, 1 + days_offset, tzinfo=UTC),
        created_by=42,
    )


def _legacy_fold(
    events: list[CandidateEvent], *, now: date, program_type: str | None
) -> tuple[
    PeriodState,
    CokeState,
    AnalysisTrackState,
    OtherTrackState,
    DifTrackState,
    FinalState | None,
    CardMode,
]:
    period = compute_period(events, now=now)
    coke = compute_coke(events, now=now)
    track_b = compute_track_b(events, now=now, program_type=program_type)
    track_c = compute_track_c(events, now=now)
    track_d = compute_track_d(events)
    final = compute_finality(events)
    mode = compute_card_mode(events, (period, coke, track_b, track_c), final)
    return period, coke, track_b, track_c, track_d, final, mode


_NOW = date(2026, 5, 30)
_PROGRAM = "Суррогатное материнство"

_CASES = [
    pytest.param([], id="empty"),
    pytest.param(
        [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
            ),
        ],
        id="coke_active",
    ),
    pytest.param(
        [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-05-20"},
            ),
            _ev(
                2,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-05"},
                days_offset=4,
            ),
        ],
        id="period_plus_coke",
    ),
    pytest.param(
        [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "analysis",
                    "appointment_date": "2026-06-10",
                    "is_retake": False,
                },
            ),
        ],
        id="analyses_active",
    ),
]


@pytest.mark.parametrize("events", _CASES)
def test_fold_card_states_matches_legacy(events: list[CandidateEvent]) -> None:
    legacy = _legacy_fold(events, now=_NOW, program_type=_PROGRAM)
    folded = fold_card_states(events, now=_NOW, program_type=_PROGRAM)
    assert (
        folded.period,
        folded.coke,
        folded.track_b,
        folded.track_c,
        folded.track_d,
        folded.final,
        folded.mode,
    ) == legacy
