"""S32: TrackBStageKind enum (per-stage state for independent Track B stages)."""

from potential.models.enums import TrackBStageKind


def test_track_b_stage_kind_values():
    assert TrackBStageKind.EMPTY == "empty"
    assert TrackBStageKind.ACTIVE == "active"
    assert TrackBStageKind.CLOSED_SUCCESS == "closed_success"
    assert TrackBStageKind.CLOSED_NEGATIVE == "closed_negative"


def test_track_b_stage_kind_is_str_enum():
    assert isinstance(TrackBStageKind.EMPTY, str)
