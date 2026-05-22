"""S47 — _track_b_sub_group new order: 🤒→🥼→🥼🥼→🧪."""

from __future__ import annotations

from datetime import datetime

from potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.services.track_state.sort_key import _track_b_sub_group

_TS = datetime(2026, 5, 1)


def _row(track_b: AnalysisTrackState) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="X",
        pipeline_added_at=_TS,
        period=PeriodState(),
        coke=CokeState(),
        track_b=track_b,
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.TREATMENT,
        sort_key=(0, 0, 0.0, 0),
    )


def test_treatment_is_first() -> None:
    row = _row(AnalysisTrackState(kind=TrackStateKind.TREATMENT_ACTIVE))
    assert _track_b_sub_group(row) == 0


def test_doctor_1st_is_second() -> None:
    row = _row(
        AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE, substage="doctor_1st_waiting"
        ),
    )
    assert _track_b_sub_group(row) == 1


def test_donor_verdict_is_third() -> None:
    row = _row(AnalysisTrackState(kind=TrackStateKind.WAITING_DONOR_VERDICT))
    assert _track_b_sub_group(row) == 2


def test_analyses_is_fourth() -> None:
    row = _row(
        AnalysisTrackState(kind=TrackStateKind.ANALYSIS_ACTIVE, substage="appointment"),
    )
    assert _track_b_sub_group(row) == 3
