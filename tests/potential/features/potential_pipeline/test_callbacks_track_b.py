"""Track B sub-card callback data: 64-byte limit + roundtrip (Phase S5)."""

from __future__ import annotations

import pytest

from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)


@pytest.mark.parametrize("action", list(TrackBSubAction))
def test_all_track_b_sub_actions_pack_under_limit(action: TrackBSubAction) -> None:
    packed = TrackBSub(action=action).pack()
    assert len(packed.encode("utf-8")) <= 64


def test_pack_unpack_roundtrip_verdict_treatment() -> None:
    packed = TrackBSub(action=TrackBSubAction.VERDICT_TREATMENT).pack()
    parsed = TrackBSub.unpack(packed)
    assert parsed.action is TrackBSubAction.VERDICT_TREATMENT


def test_pack_unpack_roundtrip_treatment_prolong() -> None:
    """Worst-case action name length."""
    packed = TrackBSub(action=TrackBSubAction.TREATMENT_PROLONG).pack()
    parsed = TrackBSub.unpack(packed)
    assert parsed.action is TrackBSubAction.TREATMENT_PROLONG


def test_track_b_sub_has_distinct_prefix_from_period_sub() -> None:
    """Avoid Track A vs B callback collisions in router dispatch."""
    from potential.features.potential_pipeline.callbacks import (
        PeriodSub,
        PeriodSubAction,
    )

    psub = PeriodSub(action=PeriodSubAction.WAITING_BACK).pack()
    trkb = TrackBSub(action=TrackBSubAction.WAITING_BACK).pack()
    assert psub.startswith("psub:")
    assert trkb.startswith("trkb:")
    assert psub != trkb
