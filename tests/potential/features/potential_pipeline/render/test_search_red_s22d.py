"""S22d §18 — search button turns red when query returns 0 results."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.list_view import build_list_keyboard
from potential.models.enums import (
    CardMode,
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


class TestSearchButtonRedState:
    def test_search_with_results_is_green(self) -> None:
        data = ListPageData(
            rows=tuple(_row(i) for i in range(1, 4)),
            page=1,
            total_pages=1,
            total=3,
            filter=None,
            counts={},
            search_query="test",
        )
        kb = build_list_keyboard(data)
        search_row = kb.inline_keyboard[-1]
        search_btn = search_row[0]
        assert search_btn.style == "success"

    def test_search_with_zero_results_is_red(self) -> None:
        data = ListPageData(
            rows=(),
            page=1,
            total_pages=0,
            total=0,
            filter=None,
            counts={},
            search_query="xyz",
        )
        kb = build_list_keyboard(data)
        search_row = kb.inline_keyboard[-1]
        search_btn = search_row[0]
        assert search_btn.style == "danger"

    def test_no_search_is_blue(self) -> None:
        data = ListPageData(
            rows=tuple(_row(i) for i in range(1, 4)),
            page=1,
            total_pages=1,
            total=3,
            filter=None,
            counts={},
        )
        kb = build_list_keyboard(data)
        search_row = kb.inline_keyboard[-1]
        search_btn = search_row[0]
        assert search_btn.style == "primary"
