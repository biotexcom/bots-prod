"""S47 — _track_b_sub_group order: 🤒→🥼→🥼🥼→🧪 (per-stage winner)."""

from __future__ import annotations

from datetime import datetime

from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.models.treatment_state import TreatmentState
from potential.services.track_state.sort_key import _track_b_sub_group

_TS = datetime(2026, 5, 1)


def _row(
    *,
    analyses: AnalysesState | None = None,
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
    treatment: TreatmentState | None = None,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="X",
        pipeline_added_at=_TS,
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(),  # transitional; field removed in D2
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.TREATMENT,
        sort_key=(0, 0, 0.0, 0),
        analyses=analyses or AnalysesState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
        treatment=treatment or TreatmentState(),
    )


def test_treatment_is_first() -> None:
    row = _row(treatment=TreatmentState(kind=TrackBStageKind.ACTIVE))
    assert _track_b_sub_group(row) == 0


def test_doctor_1st_is_second() -> None:
    row = _row(doctor_1st=Doctor1stState(kind=TrackBStageKind.ACTIVE))
    assert _track_b_sub_group(row) == 1


def test_donor_verdict_is_third() -> None:
    row = _row(doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE))
    assert _track_b_sub_group(row) == 2


def test_analyses_is_fourth() -> None:
    row = _row(analyses=AnalysesState(kind=TrackBStageKind.ACTIVE))
    assert _track_b_sub_group(row) == 3
