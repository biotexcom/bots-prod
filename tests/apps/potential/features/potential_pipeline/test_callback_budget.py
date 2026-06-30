"""64-byte budget test for sub-card CallbackData with worst-case contact_id.

Phase S6-0b: every sub-card CallbackData encodes `contact_id`. The worst-case
packed string is `<prefix>:<longest_action>:<int64_max>`. This test asserts
that even with the maximum int64 contact_id (Telegram user IDs and DB BIGINT
PKs both fit in int64), the packed bytes stay under the 64-byte Telegram
limit. Failing this test would mean a future action enum addition pushed
past the budget -- shorten the action name before merging.
"""

from __future__ import annotations

from typing import Final

import pytest
from aiogram.filters.callback_data import CallbackData

from apps.potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
    ProgramChoice,
    ProgramChoiceAction,
    TrackBSub,
    TrackBSubAction,
    TrackDSub,
    TrackDSubAction,
)

# int64 max -- worst case packed length for the contact_id segment.
_INT64_MAX: Final[int] = 9_223_372_036_854_775_807


def _build_period(action: PeriodSubAction) -> CallbackData:
    return PeriodSub(action=action, contact_id=_INT64_MAX)


def _build_track_b(action: TrackBSubAction) -> CallbackData:
    return TrackBSub(action=action, contact_id=_INT64_MAX)


_CASES: list[tuple[CallbackData, str]] = [
    *[(_build_period(a), f"PeriodSub.{a.value}") for a in PeriodSubAction],
    *[(_build_track_b(a), f"TrackBSub.{a.value}") for a in TrackBSubAction],
]


@pytest.mark.parametrize(("cb", "label"), _CASES)
def test_sub_card_callback_fits_in_64_bytes(cb: CallbackData, label: str) -> None:
    packed = cb.pack()
    size = len(packed.encode("utf-8"))
    assert size <= 64, f"{label}: {size} bytes in {packed!r}"


def test_period_sub_round_trip_with_int64_contact_id() -> None:
    cb = PeriodSub(
        action=PeriodSubAction.WAITING_START_COKE,
        contact_id=_INT64_MAX,
    )
    parsed = PeriodSub.unpack(cb.pack())
    assert parsed.action is PeriodSubAction.WAITING_START_COKE
    assert parsed.contact_id == _INT64_MAX


def test_track_b_sub_round_trip_with_int64_contact_id() -> None:
    cb = TrackBSub(
        action=TrackBSubAction.TREATMENT_PROLONG,
        contact_id=_INT64_MAX,
    )
    parsed = TrackBSub.unpack(cb.pack())
    assert parsed.action is TrackBSubAction.TREATMENT_PROLONG
    assert parsed.contact_id == _INT64_MAX


_TRACK_D_CASES: list[tuple[CallbackData, str]] = [
    *(
        (TrackDSub(action=a, contact_id=_INT64_MAX), f"TrackDSub.{a.value}")
        for a in TrackDSubAction
    ),
]


@pytest.mark.parametrize(("cb", "label"), _TRACK_D_CASES)
def test_track_d_sub_callback_fits_in_64_bytes(
    cb: CallbackData,
    label: str,
) -> None:
    packed = cb.pack()
    size = len(packed.encode("utf-8"))
    assert size <= 64, f"{label}: {size} bytes in {packed!r}"


def test_track_d_sub_round_trip_with_int64_contact_id() -> None:
    cb = TrackDSub(
        action=TrackDSubAction.DIF_OK,
        contact_id=_INT64_MAX,
    )
    parsed = TrackDSub.unpack(cb.pack())
    assert parsed.action is TrackDSubAction.DIF_OK
    assert parsed.contact_id == _INT64_MAX


def test_program_choice_packed_size_within_64_bytes() -> None:
    """Phase S15b — `ProgramChoice` callback fits in 64 bytes for every action."""
    for action in ProgramChoiceAction:
        packed = ProgramChoice(action=action).pack()
        assert len(packed.encode("utf-8")) <= 64, (
            f"ProgramChoice({action}) packs to {len(packed)} bytes"
        )
        assert packed.startswith("prog:"), packed
