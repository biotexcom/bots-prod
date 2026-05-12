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


def test_row_name_is_bold() -> None:
    _lang_var.set("ru")
    line = ListTemplates.row(index=1, name="Мафтуна Азимова", state_lines=["🌙 12 мая"])
    assert "<b>Мафтуна Азимова</b>" in line
    assert line.startswith("1. <b>Мафтуна Азимова</b>")


def test_row_bold_name_html_escapes_user_input() -> None:
    _lang_var.set("ru")
    line = ListTemplates.row(index=2, name="<script>alert</script>", state_lines=[])
    assert "<script>" not in line
    assert "<b>&lt;script&gt;alert&lt;/script&gt;</b>" in line


def test_row_no_name_fallback_is_bold() -> None:
    _lang_var.set("ru")
    line = ListTemplates.row(index=3, name=None, state_lines=["🆕"])
    assert "<b>без имени</b>" in line


def test_row_no_name_fallback_is_bold_uz() -> None:
    _lang_var.set("uz")
    line = ListTemplates.row(index=3, name=None, state_lines=["🆕"])
    assert "<b>ismsiz</b>" in line


def test_row_new_format_with_bold() -> None:
    _lang_var.set("ru")
    line = ListTemplates.row(index=1, name="Зарина", state_lines=["🆕"])
    assert line == "1. <b>Зарина</b> 🆕"


def test_row_with_short_text_line() -> None:
    _lang_var.set("ru")
    line = ListTemplates.row(
        index=4,
        name="Нигора Каримова",
        state_lines=[
            "🤒 12 мая через 5 дн.",
            "<b>«антибиотики»</b>",
            "💊 22 мая 5/21",
        ],
    )
    assert "   ↳ 🤒 12 мая через 5 дн." in line
    assert "      <b>«антибиотики»</b>" in line
    assert "   ↳ 💊 22 мая 5/21" in line
    assert "   ↳ <b>«" not in line


def test_row_with_single_short_line() -> None:
    _lang_var.set("ru")
    line = ListTemplates.row(
        index=9,
        name="Камила",
        state_lines=["🔖 30 мая через 23 дн.", "<b>«ГВ»</b>"],
    )
    assert "   ↳ 🔖 30 мая через 23 дн." in line
    assert "      <b>«ГВ»</b>" in line


def test_row_idle_with_short() -> None:
    _lang_var.set("ru")
    line = ListTemplates.row(
        index=7,
        name="Зарина",
        state_lines=["💤 ❌ 🤒 23 мар.", "<b>«не лечилась»</b>"],
    )
    assert "   ↳ 💤 ❌ 🤒 23 мар." in line
    assert "      <b>«не лечилась»</b>" in line


_SEPARATOR = "┈" * 12


def test_header_today_bold_with_counter_ru() -> None:
    _lang_var.set("ru")
    text = ListTemplates.header_today(header_date="🗓 Чт, 7 мая", shown=5, total=39)
    assert text == f"<b>🗓 Чт, 7 мая</b>  <b>5/39</b>\n{_SEPARATOR}"


def test_header_today_bold_with_counter_uz() -> None:
    _lang_var.set("uz")
    text = ListTemplates.header_today(header_date="🗓 Pay, 7 may", shown=5, total=39)
    assert text == f"<b>🗓 Pay, 7 may</b>  <b>5/39</b>\n{_SEPARATOR}"


def test_header_today_last_page_partial() -> None:
    _lang_var.set("ru")
    text = ListTemplates.header_today(header_date="🗓 Чт, 7 мая", shown=39, total=39)
    assert "<b>39/39</b>" in text


def test_header_today_no_old_format() -> None:
    _lang_var.set("ru")
    text = ListTemplates.header_today(header_date="🗓 Чт, 7 мая", shown=5, total=39)
    assert "в работе" not in text
    assert "·" not in text.split("\n")[0]


def test_header_with_filter_same_format() -> None:
    _lang_var.set("ru")
    text = ListTemplates.header_with_filter(
        header_date="🗓 Чт, 7 мая",
        shown=5,
        total=12,
    )
    assert text == f"<b>🗓 Чт, 7 мая</b>  <b>5/12</b>\n{_SEPARATOR}"
    assert "фильтр" not in text.lower()


def test_empty_search_results_ru() -> None:
    _lang_var.set("ru")
    assert ListTemplates.empty_search_results() == "<b>«Ничего не найдено»</b>"


def test_empty_search_results_uz() -> None:
    _lang_var.set("uz")
    assert ListTemplates.empty_search_results() == "<b>«Hech narsa topilmadi»</b>"


def test_empty_search_results_uz_differs_from_ru() -> None:
    _lang_var.set("ru")
    ru = ListTemplates.empty_search_results()
    _lang_var.set("uz")
    uz = ListTemplates.empty_search_results()
    assert ru != uz
