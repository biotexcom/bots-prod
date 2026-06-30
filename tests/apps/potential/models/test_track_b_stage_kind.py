"""S32: TrackBStageKind enum (per-stage state for independent Track B stages)."""

from apps.potential.models.enums import TrackBStageKind


def test_track_b_stage_kind_values() -> None:
    assert TrackBStageKind.EMPTY.value == "empty"
    assert TrackBStageKind.ACTIVE.value == "active"
    assert TrackBStageKind.CLOSED_SUCCESS.value == "closed_success"
    assert TrackBStageKind.CLOSED_NEGATIVE.value == "closed_negative"


def test_track_b_stage_kind_is_str_enum() -> None:
    assert isinstance(TrackBStageKind.EMPTY, str)
