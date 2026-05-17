"""S22c §15 — header counter shows filtered/total counts."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.list_view import build_list_text
from potential.models.enums import (
    CardMode,
    FilterCategory,
    PriorityGroup,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow, ListPageData
from potential.models.track_state import (
    AnalysisTrackState,
    DifTrackState,
    OtherTrackState,
    CokeState,
    PeriodState,
    CokeState,
    PeriodState,
    PeriodTrackState,
)

TODAY = date(2026, 5, 12)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _row(i: int) -> CandidateRow:
    return CandidateRow(
        id=i,
        name=f"n{i}",
        pipeline_added_at=datetime(2026, 4, 1),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, -i),
        period=PeriodState(), coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
    )


class TestHeaderCounter:
    def test_no_filter_shows_total_slash_total(self) -> None:
        data = ListPageData(
            rows=tuple(_row(i) for i in range(1, 4)),
            page=1,
            total_pages=1,
            total=20,
            filter=None,
            counts={},
        )
        text = build_list_text(data, today=TODAY)
        assert "20/20" in text

    def test_filter_shows_filtered_slash_unfiltered(self) -> None:
        data = ListPageData(
            rows=tuple(_row(i) for i in range(1, 4)),
            page=1,
            total_pages=1,
            total=4,
            filter=FilterCategory.TRACK_A,
            counts={},
            total_unfiltered=34,
        )
        text = build_list_text(data, today=TODAY)
        assert "4/34" in text

    def test_search_shows_matched_slash_total(self) -> None:
        data = ListPageData(
            rows=tuple(_row(i) for i in range(1, 3)),
            page=1,
            total_pages=1,
            total=2,
            filter=None,
            counts={},
            total_unfiltered=34,
            search_query="test",
        )
        text = build_list_text(data, today=TODAY)
        assert "2/34" in text
