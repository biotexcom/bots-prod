"""S22d §14 — filter keyboard with sub-filter buttons at Level 1/2."""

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
        priority_group=PriorityGroup.COKE,
        sort_key=(0, 0, 0.0, -i),
        period=PeriodState(), coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
    )


def _counts() -> dict[FilterCategory, int]:
    return dict.fromkeys(FilterCategory, 5)


def _sub_counts_a() -> dict[SubFilterKind, int]:
    return {SubFilterKind.COKE: 3, SubFilterKind.PERIOD: 2}


def _data(n: int, *, page: int = 1, total_pages: int = 1) -> ListPageData:
    return ListPageData(
        rows=tuple(_row(i) for i in range(1, n + 1)),
        page=page,
        total_pages=total_pages,
        total=n,
        filter=FilterCategory.TRACK_A,
        counts=_counts(),
        sub_counts=_sub_counts_a(),
    )


class TestSubFilterLevel1:
    def test_multi_icon_shows_sub_buttons_not_category_buttons(self) -> None:
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts=_counts(),
            data=_data(3),
            sub_counts=_sub_counts_a(),
        )
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert "💊" in all_texts
        assert "🌙" in all_texts
        assert "🆕" not in all_texts
        assert "💤" not in all_texts

    def test_sub_buttons_all_blue_when_no_sub_selected(self) -> None:
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts=_counts(),
            data=_data(3),
            sub_counts=_sub_counts_a(),
        )
        sub_row = None
        for row in kb.inline_keyboard:
            if any(b.text == "💊" for b in row):
                sub_row = row
                break
        assert sub_row is not None
        for btn in sub_row:
            assert btn.callback_data is not None
            assert btn.callback_data.startswith("sf:")
            assert btn.style == "primary"

    def test_sub_button_red_when_count_zero(self) -> None:
        zero_counts = {SubFilterKind.COKE: 0, SubFilterKind.PERIOD: 2}
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts=_counts(),
            data=_data(3),
            sub_counts=zero_counts,
        )
        sub_row = None
        for row in kb.inline_keyboard:
            if any(b.text == "💊" for b in row):
                sub_row = row
                break
        assert sub_row is not None
        coke_btn = sub_row[0]
        assert coke_btn.style == "danger"

    def test_back_and_reset_buttons_present(self) -> None:
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts=_counts(),
            data=_data(3),
            sub_counts=_sub_counts_a(),
        )
        last_row = kb.inline_keyboard[-1]
        texts = [b.text for b in last_row]
        assert any("Назад" in t for t in texts)
        assert any("Сбросить" in t for t in texts)


class TestSubFilterLevel2:
    def test_selected_sub_green_others_blue(self) -> None:
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts=_counts(),
            data=_data(3),
            sub_counts=_sub_counts_a(),
            sub_filter=SubFilterKind.COKE,
        )
        sub_row = None
        for row in kb.inline_keyboard:
            if any(b.text == "💊" for b in row):
                sub_row = row
                break
        assert sub_row is not None
        coke_btn = next(b for b in sub_row if b.text == "💊")
        period_btn = next(b for b in sub_row if b.text == "🌙")
        assert coke_btn.style == "success"
        assert period_btn.style == "primary"

    def test_track_b_has_3_sub_buttons(self) -> None:
        sub_counts_b = {
            SubFilterKind.DOCTOR: 2,
            SubFilterKind.TREATMENT: 1,
            SubFilterKind.ANALYSES: 3,
        }
        data = ListPageData(
            rows=tuple(_row(i) for i in range(1, 4)),
            page=1,
            total_pages=1,
            total=3,
            filter=FilterCategory.TRACK_B,
            counts=_counts(),
            sub_counts=sub_counts_b,
        )
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_B,
            counts=_counts(),
            data=data,
            sub_counts=sub_counts_b,
        )
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert "🥼" in all_texts
        assert "🤒" in all_texts
        assert "🧪" in all_texts


class TestSingleIconNoSubFilter:
    def test_single_icon_shows_category_buttons(self) -> None:
        data = ListPageData(
            rows=tuple(_row(i) for i in range(1, 4)),
            page=1,
            total_pages=1,
            total=3,
            filter=FilterCategory.NEW,
            counts=_counts(),
        )
        kb = build_filter_keyboard(
            active=FilterCategory.NEW,
            counts=_counts(),
            data=data,
        )
        all_texts = [b.text for row in kb.inline_keyboard for b in row]
        assert "🆕" in all_texts
        assert "💊🌙" in all_texts
        assert "💤" in all_texts
