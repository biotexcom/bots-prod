"""ListTemplates must be bilingual -- UZ branch asserted per §0."""

from collections.abc import Generator

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.list import ListTemplates


@pytest.fixture(autouse=True)
def _reset_lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def test_header_no_filter_ru() -> None:
    _lang_var.set("ru")
    assert ListTemplates.header(total=47, filter_label=None) == "📋 Потенциальные (47)"


def test_header_no_filter_uz() -> None:
    _lang_var.set("uz")
    assert ListTemplates.header(total=47, filter_label=None) == "📋 Potensial (47)"


def test_header_with_filter_ru() -> None:
    _lang_var.set("ru")
    text = ListTemplates.header(
        total=47,
        filter_label="⏳ Ждут месячные",
        matched=5,
    )
    assert "5/47" in text
    assert "Фильтр" in text
    assert "⏳ Ждут месячные" in text


def test_empty_list_placeholder_uz_differs_from_ru() -> None:
    _lang_var.set("ru")
    ru = ListTemplates.empty_placeholder()
    _lang_var.set("uz")
    uz = ListTemplates.empty_placeholder()
    assert ru != uz


def test_row_format_uses_name_and_state() -> None:
    _lang_var.set("ru")
    line = ListTemplates.row(
        index=1,
        name="Маша",
        state_lines=["⏳ Ждём месячные"],
    )
    assert "1." in line
    assert "Маша" in line
    assert "Ждём месячные" in line


def test_button_pagination_labels_exist() -> None:
    assert ListTemplates.btn_first() == "⏮"
    assert ListTemplates.btn_prev() == "◀"
    assert ListTemplates.btn_next() == "▶"
    assert ListTemplates.btn_last() == "⏭"


def test_page_counter_format() -> None:
    _lang_var.set("ru")
    assert ListTemplates.btn_page_counter(page=2, total_pages=5) == "2/5"
    _lang_var.set("uz")
    assert ListTemplates.btn_page_counter(page=2, total_pages=5) == "2/5"


def test_filter_button_label_bilingual() -> None:
    _lang_var.set("ru")
    assert "Фильтр" in ListTemplates.btn_filter()
    _lang_var.set("uz")
    assert "Filtr" in ListTemplates.btn_filter()


def test_popup_refreshed_no_dot_separator_ru() -> None:
    _lang_var.set("ru")
    text = ListTemplates.popup_refreshed(time_str="17:42")
    assert text == "✅ Обновлено 17:42"
    assert "·" not in text


def test_popup_refreshed_no_dot_separator_uz() -> None:
    _lang_var.set("uz")
    text = ListTemplates.popup_refreshed(time_str="17:42")
    assert text == "✅ Yangilandi 17:42"
    assert "·" not in text


def test_popup_no_prev_page_ru() -> None:
    _lang_var.set("ru")
    assert ListTemplates.popup_no_prev_page() == "Это первая страница"


def test_popup_no_prev_page_uz() -> None:
    _lang_var.set("uz")
    assert ListTemplates.popup_no_prev_page() == "Bu birinchi sahifa"


def test_popup_no_next_page_ru() -> None:
    _lang_var.set("ru")
    assert ListTemplates.popup_no_next_page() == "Это последняя страница"


def test_popup_no_next_page_uz() -> None:
    _lang_var.set("uz")
    assert ListTemplates.popup_no_next_page() == "Bu oxirgi sahifa"
