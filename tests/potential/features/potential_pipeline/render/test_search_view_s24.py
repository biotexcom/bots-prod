"""S24 §2 — card selection + pagination always visible in search keyboard."""

from __future__ import annotations

import inspect
from collections.abc import Generator
from datetime import datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.search_view import (
    build_search_keyboard,
    fire_and_forget_search_keyboard,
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


def _page_data(
    *,
    rows: int = 3,
    total_pages: int = 1,
    query: str | None = "test",
) -> ListPageData:
    return ListPageData(
        rows=tuple(_row(i) for i in range(1, rows + 1)),
        page=1,
        total_pages=total_pages,
        total=rows,
        filter=None,
        counts={},
        search_query=query,
    )


class TestSearchKeyboardAlwaysShowsPagination:
    def test_single_page_with_query_shows_card_selection(self) -> None:
        data = _page_data(rows=3, total_pages=1)
        kb = build_search_keyboard(query="test", data=data)
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert any(t == "1" for t in all_texts)

    def test_single_page_with_query_shows_pagination(self) -> None:
        data = _page_data(rows=3, total_pages=1)
        kb = build_search_keyboard(query="test", data=data)
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert any("1/1" in t for t in all_texts)

    def test_data_without_query_shows_card_selection(self) -> None:
        data = _page_data(rows=3, total_pages=1, query=None)
        kb = build_search_keyboard(query=None, data=data)
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert any(t == "1" for t in all_texts)

    def test_data_without_query_shows_pagination(self) -> None:
        data = _page_data(rows=3, total_pages=1, query=None)
        kb = build_search_keyboard(query=None, data=data)
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert any("1/1" in t for t in all_texts)

    def test_no_data_no_card_selection(self) -> None:
        kb = build_search_keyboard(query=None, data=None)
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert not any(t.isdigit() and int(t) < 10 for t in all_texts)

    def test_empty_rows_no_card_selection(self) -> None:
        data = ListPageData(
            rows=(),
            page=1,
            total_pages=0,
            total=0,
            filter=None,
            counts={},
        )
        kb = build_search_keyboard(query="test", data=data)
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert not any("0/0" in t or "1/0" in t for t in all_texts)


def test_fire_and_forget_search_with_list_is_importable() -> None:
    from potential.features.potential_pipeline.render.search_view import (
        fire_and_forget_search_with_list,
    )

    assert callable(fire_and_forget_search_with_list)


def test_fire_and_forget_search_keyboard_accepts_data_param() -> None:
    sig = inspect.signature(fire_and_forget_search_keyboard)
    assert "data" in sig.parameters
