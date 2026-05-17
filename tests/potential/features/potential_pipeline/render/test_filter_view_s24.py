"""S24 §2 — card selection + pagination always visible in filter keyboard."""

from __future__ import annotations

import inspect
from collections.abc import Generator
from datetime import datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.filter_view import (
    build_filter_keyboard,
    fire_and_forget_filter_keyboard,
)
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


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _zero_counts() -> dict[FilterCategory, int]:
    return dict.fromkeys(FilterCategory, 0)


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


def _page_data(*, rows: int = 3, total_pages: int = 1) -> ListPageData:
    return ListPageData(
        rows=tuple(_row(i) for i in range(1, rows + 1)),
        page=1,
        total_pages=total_pages,
        total=rows,
        filter=FilterCategory.NEW,
        counts=_zero_counts(),
    )


class TestFilterKeyboardAlwaysShowsPagination:
    def test_single_page_with_data_shows_card_selection(self) -> None:
        data = _page_data(rows=3, total_pages=1)
        kb = build_filter_keyboard(
            active=FilterCategory.NEW,
            counts=_zero_counts(),
            data=data,
        )
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert any(t == "1" for t in all_texts)

    def test_single_page_with_data_shows_pagination(self) -> None:
        data = _page_data(rows=3, total_pages=1)
        kb = build_filter_keyboard(
            active=FilterCategory.NEW,
            counts=_zero_counts(),
            data=data,
        )
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert any("1/1" in t for t in all_texts)

    def test_multi_page_shows_pagination(self) -> None:
        data = _page_data(rows=5, total_pages=3)
        kb = build_filter_keyboard(
            active=FilterCategory.NEW,
            counts=_zero_counts(),
            data=data,
        )
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert any("1/3" in t for t in all_texts)

    def test_no_data_no_card_selection(self) -> None:
        kb = build_filter_keyboard(
            active=FilterCategory.NEW,
            counts=_zero_counts(),
            data=None,
        )
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert not any(t.isdigit() and int(t) < 10 for t in all_texts)

    def test_empty_rows_no_card_selection(self) -> None:
        data = ListPageData(
            rows=(),
            page=1,
            total_pages=0,
            total=0,
            filter=FilterCategory.NEW,
            counts=_zero_counts(),
        )
        kb = build_filter_keyboard(
            active=FilterCategory.NEW,
            counts=_zero_counts(),
            data=data,
        )
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert not any("1/1" in t for t in all_texts)


def test_fire_and_forget_filter_keyboard_accepts_data_param() -> None:
    sig = inspect.signature(fire_and_forget_filter_keyboard)
    assert "data" in sig.parameters
