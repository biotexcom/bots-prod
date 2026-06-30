"""PeriodSub callback data invariants -- packed bytes within 64-byte limit."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)


def test_all_period_sub_actions_pack_under_limit() -> None:
    # Worst-case contact_id is int64 max (Telegram user_id range).
    cid = 9_223_372_036_854_775_807
    for action in PeriodSubAction:
        packed = PeriodSub(action=action, contact_id=cid).pack()
        assert len(packed.encode("utf-8")) <= 64, (action, packed)


def test_period_sub_action_members_complete() -> None:
    """Phase S14 Task 8.2: COKE_RESCHEDULE + COKE_EXTEND added for 5-button layout."""
    expected = {
        "waiting_back",
        "waiting_reschedule",
        "waiting_cancel",
        "waiting_start_coke",
        "coke_back",
        "coke_finish",
        "coke_stop",
        "coke_reschedule",
        "coke_extend",
    }
    assert {a.value for a in PeriodSubAction} == expected


def test_period_sub_roundtrip_pack_unpack() -> None:
    cb = PeriodSub(action=PeriodSubAction.WAITING_START_COKE, contact_id=42)
    packed = cb.pack()
    assert packed == "psub:waiting_start_coke:42"
    unpacked = PeriodSub.unpack(packed)
    assert unpacked == cb
