"""Track B sub-card callback data: 64-byte limit + roundtrip (Phase S5)."""

from __future__ import annotations

import pytest

from apps.potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)


@pytest.mark.parametrize("action", list(TrackBSubAction))
def test_all_track_b_sub_actions_pack_under_limit(action: TrackBSubAction) -> None:
    # Worst-case contact_id is int64 max (Telegram user_id range).
    cid = 9_223_372_036_854_775_807
    packed = TrackBSub(action=action, contact_id=cid).pack()
    assert len(packed.encode("utf-8")) <= 64


def test_pack_unpack_roundtrip_verdict_treatment() -> None:
    packed = TrackBSub(action=TrackBSubAction.VERDICT_TREATMENT, contact_id=42).pack()
    parsed = TrackBSub.unpack(packed)
    assert parsed.action is TrackBSubAction.VERDICT_TREATMENT
    assert parsed.contact_id == 42


def test_pack_unpack_roundtrip_treatment_prolong() -> None:
    """Worst-case action name length."""
    packed = TrackBSub(action=TrackBSubAction.TREATMENT_PROLONG, contact_id=42).pack()
    parsed = TrackBSub.unpack(packed)
    assert parsed.action is TrackBSubAction.TREATMENT_PROLONG
    assert parsed.contact_id == 42


def test_track_b_sub_has_distinct_prefix_from_period_sub() -> None:
    """Avoid Track A vs B callback collisions in router dispatch."""
    from apps.potential.features.potential_pipeline.callbacks import (
        PeriodSub,
        PeriodSubAction,
    )

    psub = PeriodSub(action=PeriodSubAction.WAITING_BACK, contact_id=42).pack()
    trkb = TrackBSub(action=TrackBSubAction.WAITING_BACK, contact_id=42).pack()
    assert psub.startswith("psub:")
    assert trkb.startswith("trkb:")
    assert psub != trkb
