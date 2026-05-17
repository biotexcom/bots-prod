"""S22c §13 — filter keyboard with card selection + pagination."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.filter_view import (
    build_filter_keyboard,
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


def _counts() -> dict[FilterCategory, int]:
    c = dict.fromkeys(FilterCategory, 0)
    c[FilterCategory.TRACK_A] = 5
    return c


def _data(n: int, *, page: int = 1, total_pages: int = 1) -> ListPageData:
    return ListPageData(
        rows=tuple(_row(i) for i in range(1, n + 1)),
        page=page,
        total_pages=total_pages,
        total=n,
        filter=FilterCategory.TRACK_A,
        counts=_counts(),
    )


class TestFilterKeyboardWithData:
    def test_no_data_is_3_rows(self) -> None:
        """Backward compat: without data, layout unchanged."""
        kb = build_filter_keyboard(active=None, counts=_counts())
        assert len(kb.inline_keyboard) == 3

    def test_with_data_adds_card_and_pagination_rows(self) -> None:
        """5 rows: cards + pagination + filter_row0 + filter_row1 + back/reset."""
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts=_counts(),
            data=_data(3, total_pages=2),
        )
        assert len(kb.inline_keyboard) == 5

    def test_card_row_is_first(self) -> None:
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts=_counts(),
            data=_data(3),
        )
        assert kb.inline_keyboard[0][0].text == "1"
        assert kb.inline_keyboard[0][0].callback_data is not None
        assert kb.inline_keyboard[0][0].callback_data.startswith("lo:")

    def test_pagination_uses_fp_prefix(self) -> None:
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts=_counts(),
            data=_data(5, page=1, total_pages=3),
        )
        pagination_row = kb.inline_keyboard[1]
        next_btn = pagination_row[3]
        assert next_btn.callback_data is not None
        assert next_btn.callback_data.startswith("fp:")

    def test_single_page_shows_pagination_row(self) -> None:
        """3 items, 1 page: cards + pagination + 2 filter rows + back/reset (S24)."""
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts=_counts(),
            data=_data(3, total_pages=1),
        )
        assert len(kb.inline_keyboard) == 5

    def test_filter_buttons_still_present(self) -> None:
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts=_counts(),
            data=_data(3),
        )
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert "🆕" in all_texts
        assert "💊🌙" in all_texts
        assert "💤" in all_texts

    def test_empty_data_no_card_row(self) -> None:
        empty = ListPageData(
            rows=(),
            page=1,
            total_pages=0,
            total=0,
            filter=FilterCategory.TRACK_A,
            counts=_counts(),
        )
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts=_counts(),
            data=empty,
        )
        assert len(kb.inline_keyboard) == 3
