"""S59 Bugfix 4: _count_overdue_tracks respects coke extension_count."""

from __future__ import annotations

from datetime import date, datetime

from potential.features.potential_pipeline.render.formatting import (
    _count_overdue_tracks,
)
from potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)


def _make_row(*, coke_day: int, extension_count: int) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="Test",
        pipeline_added_at=datetime(2026, 5, 1),
        period=PeriodState(),
        coke=CokeState(
            kind=CokeKind.ACTIVE,
            coke_start=date(2026, 5, 1),
            coke_day=coke_day,
            extension_count=extension_count,
        ),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.COKE,
        sort_key=(1, 0, 0.0, 1),
    )


def test_no_extension_overdue_at_22() -> None:
    """No extension: day 22 > 21 → overdue count incremented."""
    row = _make_row(coke_day=22, extension_count=0)
    assert _count_overdue_tracks(row, today=date(2026, 5, 23)) == 1


def test_one_extension_not_overdue_at_25() -> None:
    """1 extension: day 25 ≤ 42 → NOT overdue."""
    row = _make_row(coke_day=25, extension_count=1)
    assert _count_overdue_tracks(row, today=date(2026, 5, 26)) == 0


def test_one_extension_overdue_at_43() -> None:
    """1 extension: day 43 > 42 → overdue count incremented."""
    row = _make_row(coke_day=43, extension_count=1)
    assert _count_overdue_tracks(row, today=date(2026, 6, 13)) == 1


def test_two_extensions_not_overdue_at_50() -> None:
    """2 extensions: day 50 ≤ 63 → NOT overdue."""
    row = _make_row(coke_day=50, extension_count=2)
    assert _count_overdue_tracks(row, today=date(2026, 6, 20)) == 0


def test_no_extension_not_overdue_at_exact_boundary() -> None:
    """No extension: day 21 == 21 → NOT overdue (strict >)."""
    row = _make_row(coke_day=21, extension_count=0)
    assert _count_overdue_tracks(row, today=date(2026, 5, 22)) == 0


def test_one_extension_not_overdue_at_exact_boundary() -> None:
    """1 extension: day 42 == 42 → NOT overdue (strict >)."""
    row = _make_row(coke_day=42, extension_count=1)
    assert _count_overdue_tracks(row, today=date(2026, 6, 12)) == 0
