"""List view render -- keyboard structure + empty path."""

from datetime import datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.list_view import (
    build_list_keyboard,
    build_list_text,
)
from potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow, ListPageData
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


@pytest.fixture(autouse=True)
def _reset_lang():
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


EMPTY_TRACKS = {
    "track_a": PeriodTrackState(kind=TrackStateKind.EMPTY),
    "track_b": AnalysisTrackState(kind=TrackStateKind.EMPTY),
    "track_c": OtherTrackState(kind=TrackStateKind.EMPTY),
}


def _row(i: int) -> CandidateRow:
    return CandidateRow(
        id=i,
        name=f"n{i}",
        pipeline_added_at=datetime(2026, 4, 1),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, -i),
        **EMPTY_TRACKS,
    )


def _pd(rows: tuple[CandidateRow, ...], **kw) -> ListPageData:
    kwargs: dict = {
        "rows": rows,
        "page": 1,
        "total_pages": 1,
        "total": len(rows),
        "filter": None,
        "counts": {},
    }
    kwargs.update(kw)
    return ListPageData(**kwargs)


def test_keyboard_5x2_number_buttons_when_10_rows() -> None:
    data = _pd(tuple(_row(i) for i in range(1, 11)), total=10)
    kb = build_list_keyboard(data)
    # First 2 rows = number buttons (5 each).
    assert len(kb.inline_keyboard[0]) == 5
    assert len(kb.inline_keyboard[1]) == 5


def test_keyboard_fewer_than_10_rows_shows_only_real_buttons() -> None:
    data = _pd(tuple(_row(i) for i in range(1, 4)), total=3)
    kb = build_list_keyboard(data)
    # Just 3 number buttons in first row.
    assert len(kb.inline_keyboard[0]) == 3


def test_keyboard_pagination_row_has_5_buttons() -> None:
    data = _pd(
        tuple(_row(i) for i in range(1, 11)),
        page=2,
        total_pages=5,
        total=47,
    )
    kb = build_list_keyboard(data)
    # Find a row with exactly 5 buttons -- should be the pagination row.
    pag_rows = [row for row in kb.inline_keyboard if len(row) == 5]
    assert len(pag_rows) >= 1
    last5 = pag_rows[-1]
    assert last5[0].text == "⏮"
    assert last5[1].text == "◀"
    assert "2/5" in last5[2].text
    assert last5[3].text == "▶"
    assert last5[4].text == "⏭"


def test_text_empty_shows_placeholder_only() -> None:
    data = ListPageData(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=None,
        counts={},
    )
    text = build_list_text(data)
    assert "Потенциальные" in text
    assert "Пока нет" in text


def test_text_contains_all_row_numbers() -> None:
    data = _pd(tuple(_row(i) for i in range(1, 4)), total=3)
    text = build_list_text(data)
    assert "1. " in text
    assert "2. " in text
    assert "3. " in text


def test_filter_button_present() -> None:
    data = _pd(tuple(_row(i) for i in range(1, 4)), total=3)
    kb = build_list_keyboard(data)
    # Phase S11: filter row pairs [🎯 Фильтр] with [🔄] (refresh).
    last_row = kb.inline_keyboard[-1]
    assert len(last_row) == 2
    assert "Фильтр" in last_row[0].text
    assert last_row[1].text == "🔄"


def test_filter_button_uses_pot_filter_meta_open() -> None:
    """S7: [🎯 Фильтр] uses PotFilterMeta(action=OPEN) (prefix flm) — disjoint
    from PotCard so the filter-menu sibling router catches it."""
    data = _pd(tuple(_row(i) for i in range(1, 4)), total=3)
    kb = build_list_keyboard(data)
    last_row = kb.inline_keyboard[-1]
    assert last_row[0].callback_data is not None
    assert last_row[0].callback_data.startswith("flm:")
    assert "open" in last_row[0].callback_data


def test_header_with_filter_shows_matched_over_total() -> None:
    """S11: when filter is active, header shows 'matched/total' format."""
    from potential.models.enums import FilterCategory

    data = ListPageData(
        rows=(_row(1),),
        page=1,
        total_pages=1,
        total=1,
        filter=FilterCategory.PERIOD,
        counts={FilterCategory.PERIOD: 1},
        total_unfiltered=47,
    )
    text = build_list_text(data)
    assert "1/47" in text
    assert "Месячные" in text


def test_filter_with_zero_matches_shows_header_only() -> None:
    """S11: filter active + 0 matches -> header only (no 'empty placeholder')."""
    from potential.models.enums import FilterCategory

    data = ListPageData(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=FilterCategory.TODAY_INBOX,
        counts=dict.fromkeys(FilterCategory, 0),
        total_unfiltered=10,
    )
    text = build_list_text(data)
    assert "На сегодня" in text
    assert "Пока нет кандидаток" not in text
    assert "0/10" in text
