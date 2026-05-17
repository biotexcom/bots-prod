"""S22c — shared card selection + pagination row builders."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.keyboard_parts import (
    build_card_selection_row,
    build_pagination_row,
)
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


def _data(n: int, *, page: int = 1, total_pages: int = 1) -> ListPageData:
    return ListPageData(
        rows=tuple(_row(i) for i in range(1, n + 1)),
        page=page,
        total_pages=total_pages,
        total=n,
        filter=None,
        counts={},
    )


class TestCardSelectionRow:
    def test_3_items_produces_3_buttons(self) -> None:
        row = build_card_selection_row(_data(3))
        assert len(row) == 3

    def test_5_items_produces_5_buttons(self) -> None:
        row = build_card_selection_row(_data(5))
        assert len(row) == 5

    def test_button_text_matches_display_index(self) -> None:
        data = _data(3, page=2)
        row = build_card_selection_row(data)
        assert [b.text for b in row] == ["6", "7", "8"]

    def test_button_callback_uses_pot_list_open(self) -> None:
        row = build_card_selection_row(_data(2))
        assert row[0].callback_data is not None
        assert row[0].callback_data.startswith("lo:")

    def test_empty_data_returns_empty(self) -> None:
        data = _data(0)
        row = build_card_selection_row(data)
        assert row == []


class TestPaginationRow:
    def _factory(self, page: int) -> str:
        return f"lp:{page}"

    def test_single_page_has_5_buttons(self) -> None:
        row = build_pagination_row(_data(3), page_callback=self._factory)
        assert len(row) == 5

    def test_page_counter_text(self) -> None:
        row = build_pagination_row(
            _data(5, page=2, total_pages=4),
            page_callback=self._factory,
        )
        counter = row[2]
        assert counter.text == "2/4"

    def test_first_page_prev_buttons_are_red_sentinels(self) -> None:
        row = build_pagination_row(
            _data(5, page=1, total_pages=3),
            page_callback=self._factory,
        )
        assert row[0].style == "danger"
        assert row[1].style == "danger"
        assert "lp:0" in (row[0].callback_data or "")
        assert "lp:-1" in (row[1].callback_data or "")

    def test_last_page_next_buttons_are_red_sentinels(self) -> None:
        row = build_pagination_row(
            _data(5, page=3, total_pages=3),
            page_callback=self._factory,
        )
        assert row[3].style == "danger"
        assert row[4].style == "danger"
        assert "lp:-2" in (row[3].callback_data or "")
        assert "lp:-3" in (row[4].callback_data or "")

    def test_middle_page_all_green(self) -> None:
        row = build_pagination_row(
            _data(5, page=2, total_pages=3),
            page_callback=self._factory,
        )
        assert row[0].style == "success"
        assert row[1].style == "success"
        assert row[3].style == "success"
        assert row[4].style == "success"

    def test_neighbour_icons_on_prev_next(self) -> None:
        prev_row = _row(99)
        next_row = _row(100)
        data = ListPageData(
            rows=tuple(_row(i) for i in range(1, 6)),
            page=2,
            total_pages=3,
            total=15,
            filter=None,
            counts={},
            prev_neighbour_row=prev_row,
            next_neighbour_row=next_row,
        )
        row = build_pagination_row(data, page_callback=self._factory)
        assert "🆕" in row[1].text
        assert "🆕" in row[3].text
