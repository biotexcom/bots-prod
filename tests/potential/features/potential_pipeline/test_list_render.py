"""S18a — List view render: keyboard structure + empty path + 5-per-page."""

from collections.abc import Generator
from datetime import datetime
from typing import Any

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.list_view import (
    build_list_keyboard,
    build_list_text,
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
def _reset_lang() -> Generator[None]:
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


def _pd(rows: tuple[CandidateRow, ...], **kw: Any) -> ListPageData:
    kwargs: dict[str, Any] = {
        "rows": rows,
        "page": 1,
        "total_pages": 1,
        "total": len(rows),
        "filter": None,
        "counts": {},
    }
    kwargs.update(kw)
    return ListPageData(**kwargs)


def test_keyboard_one_row_of_5_number_buttons() -> None:
    data = _pd(tuple(_row(i) for i in range(1, 6)), total=5)
    kb = build_list_keyboard(data)
    assert len(kb.inline_keyboard[0]) == 5


def test_keyboard_fewer_than_5_rows_shows_only_real_buttons() -> None:
    data = _pd(tuple(_row(i) for i in range(1, 4)), total=3)
    kb = build_list_keyboard(data)
    assert len(kb.inline_keyboard[0]) == 3


def test_keyboard_pagination_row_has_5_buttons() -> None:
    data = _pd(
        tuple(_row(i) for i in range(1, 6)),
        page=2,
        total_pages=5,
        total=25,
    )
    kb = build_list_keyboard(data)
    pag_rows = [
        row for row in kb.inline_keyboard if len(row) == 5 and row[0].text == "⏮"
    ]
    assert len(pag_rows) >= 1
    last5 = pag_rows[-1]
    assert last5[0].text == "⏮"
    assert "2/5" in last5[2].text
    assert last5[4].text == "⏭"


def test_page_counter_no_prefix() -> None:
    data = _pd(
        tuple(_row(i) for i in range(1, 6)),
        page=1,
        total_pages=3,
        total=15,
    )
    kb = build_list_keyboard(data)
    pag_rows = [
        row for row in kb.inline_keyboard if len(row) == 5 and row[0].text == "⏮"
    ]
    assert pag_rows
    counter = pag_rows[0][2].text
    assert counter == "1/3"
    assert "стр" not in counter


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
    filter_row = kb.inline_keyboard[-2]
    assert len(filter_row) == 2
    assert "Фильтр" in filter_row[0].text
    assert "Обновить" in filter_row[1].text


def test_search_button_present() -> None:
    data = _pd(tuple(_row(i) for i in range(1, 4)), total=3)
    kb = build_list_keyboard(data)
    search_row = kb.inline_keyboard[-1]
    assert len(search_row) == 1
    assert "Поиск" in search_row[0].text


def test_filter_button_uses_pot_filter_meta_open() -> None:
    data = _pd(tuple(_row(i) for i in range(1, 4)), total=3)
    kb = build_list_keyboard(data)
    filter_row = kb.inline_keyboard[-2]
    assert filter_row[0].callback_data is not None
    assert filter_row[0].callback_data.startswith("flm:")
    assert "open" in filter_row[0].callback_data


def test_header_contains_progress_counter() -> None:
    from datetime import date

    rows = tuple(_row(i) for i in range(1, 4))
    data = _pd(rows, page=1, total_pages=1, total=3)
    text = build_list_text(data, today=date(2026, 5, 7))
    assert "<b>3/3</b>" in text


def test_header_progress_counter_page2() -> None:
    from datetime import date

    rows = tuple(_row(i) for i in range(1, 6))
    data = _pd(rows, page=2, total_pages=3, total=12)
    text = build_list_text(data, today=date(2026, 5, 7))
    assert "<b>12/12</b>" in text


def test_header_contains_separator() -> None:
    from datetime import date

    rows = tuple(_row(i) for i in range(1, 3))
    data = _pd(rows, page=1, total_pages=1, total=2)
    text = build_list_text(data, today=date(2026, 5, 7))
    assert "┈" * 12 in text
    assert "┈" * 13 not in text


def test_header_bold_date() -> None:
    from datetime import date

    rows = tuple(_row(i) for i in range(1, 3))
    data = _pd(rows, page=1, total_pages=1, total=2)
    text = build_list_text(data, today=date(2026, 5, 7))
    assert text.startswith("<b>🗓")
    assert "</b>" in text.split("\n")[0]


def test_header_filter_no_label_in_text() -> None:
    from datetime import date

    from potential.models.enums import FilterCategory

    rows = tuple(_row(i) for i in range(1, 4))
    data = _pd(
        rows,
        page=1,
        total_pages=1,
        total=3,
        filter=FilterCategory.TRACK_A,
        total_unfiltered=39,
    )
    text = build_list_text(data, today=date(2026, 5, 7))
    assert "фильтр" not in text.lower()
    assert "<b>3/39</b>" in text


def test_header_with_filter_shows_shown_over_filtered_total() -> None:
    from potential.models.enums import FilterCategory

    data = ListPageData(
        rows=(_row(1),),
        page=1,
        total_pages=1,
        total=1,
        filter=FilterCategory.TRACK_A,
        counts={FilterCategory.TRACK_A: 1},
        total_unfiltered=47,
    )
    text = build_list_text(data)
    assert "<b>1/47</b>" in text


def test_filter_with_zero_matches_shows_header_only() -> None:
    from potential.models.enums import FilterCategory

    data = ListPageData(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=FilterCategory.NEW,
        counts=dict.fromkeys(FilterCategory, 0),
        total_unfiltered=10,
    )
    text = build_list_text(data)
    assert "<b>0/10</b>" in text


def test_empty_list_with_search_query_shows_not_found_ru() -> None:
    _lang_var.set("ru")
    data = _pd(
        (),
        page=1,
        total_pages=0,
        total=0,
        filter=None,
        counts={},
        search_query="мама",
    )
    text = build_list_text(data)
    assert "«Ничего не найдено»" in text
    assert "Пока нет" not in text


def test_empty_list_with_search_query_shows_not_found_uz() -> None:
    _lang_var.set("uz")
    data = _pd(
        (),
        page=1,
        total_pages=0,
        total=0,
        filter=None,
        counts={},
        search_query="мама",
    )
    text = build_list_text(data)
    assert "«Hech narsa topilmadi»" in text


def test_empty_list_with_filter_still_shows_category_text() -> None:
    _lang_var.set("ru")
    data = _pd(
        (),
        page=1,
        total_pages=0,
        total=0,
        filter=FilterCategory.NEW,
        counts=dict.fromkeys(FilterCategory, 0),
        total_unfiltered=10,
        search_query=None,
    )
    text = build_list_text(data)
    assert "Новых нет" in text
    assert "Ничего не найдено" not in text


def test_empty_list_no_search_no_filter_shows_placeholder() -> None:
    _lang_var.set("ru")
    data = _pd(
        (),
        page=1,
        total_pages=0,
        total=0,
        filter=None,
        counts={},
        search_query=None,
    )
    text = build_list_text(data)
    assert "Пока нет кандидаток" in text
