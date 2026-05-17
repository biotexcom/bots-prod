"""S32: TrackBStageKind enum + per-stage fields on AnalysisTrackState."""

from potential.models.enums import TrackBStageKind
from potential.models.track_state import AnalysisTrackState


def test_track_b_stage_kind_values():
    assert TrackBStageKind.EMPTY == "empty"
    assert TrackBStageKind.ACTIVE == "active"
    assert TrackBStageKind.CLOSED_SUCCESS == "closed_success"
    assert TrackBStageKind.CLOSED_NEGATIVE == "closed_negative"


def test_track_b_stage_kind_is_str_enum():
    assert isinstance(TrackBStageKind.EMPTY, str)


def test_analysis_track_state_has_per_stage_kinds():
    state = AnalysisTrackState()
    assert state.analyses_kind == TrackBStageKind.EMPTY
    assert state.doctor_1st_kind == TrackBStageKind.EMPTY
    assert state.treatment_kind == TrackBStageKind.EMPTY
    assert state.doctor_2nd_kind == TrackBStageKind.EMPTY


def test_analysis_track_state_per_stage_independent():
    state = AnalysisTrackState(
        analyses_kind=TrackBStageKind.ACTIVE,
        treatment_kind=TrackBStageKind.ACTIVE,
        doctor_1st_kind=TrackBStageKind.CLOSED_SUCCESS,
    )
    assert state.analyses_kind == TrackBStageKind.ACTIVE
    assert state.treatment_kind == TrackBStageKind.ACTIVE
    assert state.doctor_1st_kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.doctor_2nd_kind == TrackBStageKind.EMPTY
