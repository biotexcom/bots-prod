"""S24 — filter button sub-filter icon + always-visible pagination."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.list_view import build_list_keyboard
from potential.models.enums import (
    CardMode,
    FilterCategory,
    PriorityGroup,
    SubFilterKind,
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


def _page_data(
    *,
    filter_: FilterCategory | None = None,
    sub_filter: SubFilterKind | None = None,
    rows: int = 3,
) -> ListPageData:
    return ListPageData(
        rows=tuple(_row(i) for i in range(1, rows + 1)),
        page=1,
        total_pages=1,
        total=rows,
        filter=filter_,
        counts={},
        sub_filter=sub_filter,
    )


class TestFilterButtonSubIcon:
    def test_no_filter_shows_default_label(self) -> None:
        data = _page_data()
        kb = build_list_keyboard(data)
        filter_row = kb.inline_keyboard[-2]
        assert "🎯" in filter_row[0].text

    def test_filter_without_sub_shows_category_icons(self) -> None:
        data = _page_data(filter_=FilterCategory.TRACK_D)
        kb = build_list_keyboard(data)
        filter_row = kb.inline_keyboard[-2]
        assert "✈️💉" in filter_row[0].text

    def test_filter_with_sub_shows_sub_icon(self) -> None:
        data = _page_data(
            filter_=FilterCategory.TRACK_D,
            sub_filter=SubFilterKind.FLIGHT,
        )
        kb = build_list_keyboard(data)
        filter_row = kb.inline_keyboard[-2]
        assert "✈️" in filter_row[0].text
        assert "💉" not in filter_row[0].text

    def test_filter_with_sub_dif_shows_dif_icon(self) -> None:
        data = _page_data(
            filter_=FilterCategory.TRACK_D,
            sub_filter=SubFilterKind.DIF,
        )
        kb = build_list_keyboard(data)
        filter_row = kb.inline_keyboard[-2]
        assert "💉" in filter_row[0].text
        assert "✈️💉" not in filter_row[0].text

    def test_filter_with_sub_uses_success_style(self) -> None:
        data = _page_data(
            filter_=FilterCategory.TRACK_A,
            sub_filter=SubFilterKind.COKE,
        )
        kb = build_list_keyboard(data)
        filter_row = kb.inline_keyboard[-2]
        assert filter_row[0].style == "success"


class TestAlwaysVisiblePagination:
    def test_single_page_with_rows_shows_pagination(self) -> None:
        data = _page_data(rows=3)
        kb = build_list_keyboard(data)
        texts = [b.text for row in kb.inline_keyboard for b in row]
        assert any("1/1" in t for t in texts)

    def test_empty_list_shows_no_pagination(self) -> None:
        data = ListPageData(
            rows=(),
            page=1,
            total_pages=0,
            total=0,
            filter=None,
            counts={},
        )
        kb = build_list_keyboard(data)
        texts = [b.text for row in kb.inline_keyboard for b in row]
        assert not any("1/" in t for t in texts)

    def test_multi_page_shows_pagination(self) -> None:
        data = ListPageData(
            rows=tuple(_row(i) for i in range(1, 6)),
            page=1,
            total_pages=3,
            total=15,
            filter=None,
            counts={},
        )
        kb = build_list_keyboard(data)
        texts = [b.text for row in kb.inline_keyboard for b in row]
        assert any("1/3" in t for t in texts)
