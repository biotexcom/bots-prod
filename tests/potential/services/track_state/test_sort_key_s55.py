"""S55 bugfix 2 — sort key uses extension_count for coke end date."""

from __future__ import annotations

import copy
from datetime import date, datetime

from potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.services.track_state.priority import compute_priority_group
from potential.services.track_state.sort_key import compute_sort_key

TODAY = date(2026, 5, 22)


def _row(coke: CokeState) -> CandidateRow:
    base = CandidateRow(
        id=1,
        name="test",
        pipeline_added_at=datetime(2026, 4, 1),
        period=PeriodState(),
        coke=coke,
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        is_fresh_cycle=True,
    )
    group = compute_priority_group(base)
    return copy.replace(base, priority_group=group)


class TestSortKeyExtensionCount:
    def test_extended_coke_sort_differs_from_no_extension(self) -> None:
        """Extended coke (41d range) sorts differently from non-extended (20d)."""
        row_ext = _row(
            CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=TODAY,
                coke_day=1,
                extension_count=1,
            )
        )
        row_no_ext = _row(
            CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=TODAY,
                coke_day=1,
                extension_count=0,
            )
        )
        key_ext = compute_sort_key(row_ext, TODAY)
        key_no_ext = compute_sort_key(row_no_ext, TODAY)
        assert key_ext[1] == 41
        assert key_no_ext[1] == 20

    def test_no_extension_sort_uses_20_day_offset(self) -> None:
        row = _row(
            CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=TODAY,
                coke_day=1,
                extension_count=0,
            )
        )
        key = compute_sort_key(row, TODAY)
        assert key[1] == 20
