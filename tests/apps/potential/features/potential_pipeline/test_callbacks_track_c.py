"""Track C sub-card callback data: 64-byte limit + roundtrip (Phase S6 Phase 4)."""

from __future__ import annotations

import pytest

from apps.potential.features.potential_pipeline.callbacks import (
    TrackCSub,
    TrackCSubAction,
)


@pytest.mark.parametrize("action", list(TrackCSubAction))
def test_all_track_c_sub_actions_pack_under_limit(action: TrackCSubAction) -> None:
    # Worst-case contact_id is int64 max (Telegram user_id range).
    cid = 9_223_372_036_854_775_807
    packed = TrackCSub(action=action, contact_id=cid).pack()
    assert len(packed.encode("utf-8")) <= 64


@pytest.mark.parametrize("action", list(TrackCSubAction))
def test_pack_unpack_roundtrip_all_actions(action: TrackCSubAction) -> None:
    packed = TrackCSub(action=action, contact_id=42).pack()
    parsed = TrackCSub.unpack(packed)
    assert parsed.action is action
    assert parsed.contact_id == 42


def test_track_c_sub_has_distinct_prefix_from_track_b_sub() -> None:
    """Avoid Track B vs C callback collisions in router dispatch."""
    from apps.potential.features.potential_pipeline.callbacks import (
        TrackBSub,
        TrackBSubAction,
    )

    trkb = TrackBSub(action=TrackBSubAction.WAITING_BACK, contact_id=42).pack()
    trkc = TrackCSub(action=TrackCSubAction.OTHER_BACK, contact_id=42).pack()
    assert trkb.startswith("trkb:")
    assert trkc.startswith("trkc:")
    assert trkb != trkc


def test_track_c_sub_unique_prefix_value() -> None:
    """Pin the prefix string to catch accidental rename in PM-1 stability."""
    packed = TrackCSub(action=TrackCSubAction.OTHER_DONE, contact_id=1).pack()
    assert packed.startswith("trkc:")
