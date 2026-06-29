from __future__ import annotations

import io

import openpyxl

from libs.reporting.workbook import ReportWorkbook, SheetSpec


def _read(data: bytes) -> openpyxl.Workbook:
    return openpyxl.load_workbook(io.BytesIO(data))


def test_markdown_bold_rendered_as_rich_text() -> None:
    from openpyxl.cell.rich_text import CellRichText, TextBlock

    wb = ReportWorkbook()
    wb.add_sheet(
        SheetSpec(
            title="S",
            headers=["Note"],
            rows=[["У пациентки **хламидиоз**."]],
            rich_text_columns=frozenset({0}),
        )
    )
    ws = openpyxl.load_workbook(io.BytesIO(wb.to_bytes()), rich_text=True)["S"]
    v = ws["A2"].value
    assert isinstance(v, CellRichText)
    bold = [b.text for b in v if isinstance(b, TextBlock) and b.font.b]
    assert bold == ["хламидиоз"]  # the ** markers are gone, the word is bold


def test_bold_cells_bolds_individual_cells() -> None:
    wb = ReportWorkbook()
    wb.add_sheet(
        SheetSpec(
            title="S",
            headers=["A", "B"],
            rows=[["x", "↳ перенос"], ["y", "z"]],
            bold_cells=frozenset({(0, 1)}),  # data row 0, col 1
        )
    )
    ws = _read(wb.to_bytes())["S"]
    assert ws["B2"].font.bold is True
    assert ws["B3"].font.bold in (False, None)


def test_sheet_per_group_plus_freeze_and_autofilter() -> None:
    wb = ReportWorkbook()
    wb.add_sheet(
        SheetSpec(
            title="📊 Сводка",
            headers=["Менеджер", "Зашло", "Конв."],
            rows=[["Сабина", 10, "20%"], ["Итого", 10, "20%"]],
        )
    )
    wb.add_sheet(
        SheetSpec(
            title="👤 Сабина",
            headers=["Девушка", "Действие", "🟢 Полный текст" + "x" * 50],
            rows=[["Лола", "🌙 Месячные", "примечание " * 30]],
            wrap_columns=frozenset({2}),
        )
    )
    book = _read(wb.to_bytes())
    assert book.sheetnames == ["📊 Сводка", "👤 Сабина"]
    summary = book["📊 Сводка"]
    assert summary["A1"].value == "Менеджер"
    assert summary.freeze_panes == "A2"  # header row frozen
    assert summary.auto_filter.ref is not None


def test_column_width_at_least_header_width() -> None:
    wb = ReportWorkbook()
    wb.add_sheet(SheetSpec(title="S", headers=["LongHeaderName"], rows=[["x"]]))
    book = _read(wb.to_bytes())
    ws = book["S"]
    width = ws.column_dimensions["A"].width
    assert width >= len("LongHeaderName")


def test_emoji_status_kept_in_cell() -> None:
    wb = ReportWorkbook()
    wb.add_sheet(SheetSpec(title="S", headers=["Статус"], rows=[["🟠 2 d"]]))
    ws = _read(wb.to_bytes())["S"]
    assert ws["A2"].value == "🟠 2 d"


def test_separator_and_highlight_rows() -> None:
    wb = ReportWorkbook()
    wb.add_sheet(
        SheetSpec(
            title="S",
            headers=["A", "B"],
            rows=[["1", "x"], ["2", "y"], ["3", "z"]],
            separator_rows=frozenset({1}),  # data row 1 → Excel row 3
            highlight_rows=frozenset({2}),  # data row 2 → Excel row 4
        )
    )
    ws = _read(wb.to_bytes())["S"]
    assert ws["A3"].border.top.style == "medium"  # separator rule above the group
    assert ws["A2"].border.top.style is None  # other rows untouched
    assert ws["A4"].fill.fgColor.rgb.endswith("E2F0D9")  # today highlight
    assert ws["A2"].fill.fgColor.rgb in ("00000000", None)


def test_variation_selector_stripped_for_font_portability() -> None:
    # ↩️ (U+21A9 U+FE0F) → ↩ so it never renders as tofu in spreadsheet fonts.
    wb = ReportWorkbook()
    wb.add_sheet(SheetSpec(title="S", headers=["↩️ в обзвон"], rows=[["x"]]))
    ws = _read(wb.to_bytes())["S"]
    assert ws["A1"].value == "↩ в обзвон"
    assert "️" not in ws["A1"].value


def test_bold_columns_bolds_data_cells_only() -> None:
    wb = ReportWorkbook()
    wb.add_sheet(
        SheetSpec(
            title="S",
            headers=["Девушка", "Прочее"],
            rows=[["Лола", "x"], ["Аня", "y"]],
            bold_columns=frozenset({0}),
        )
    )
    ws = _read(wb.to_bytes())["S"]
    assert ws["A2"].font.bold is True  # data cell in bold column
    assert ws["A3"].font.bold is True
    assert ws["B2"].font.bold in (False, None)  # other column not bold


def test_emoji_header_is_wide_enough_for_arrow_and_glyph() -> None:
    # An emoji header over single-digit content must NOT come out squished: emoji
    # count as 2 units + room for the autofilter ▼ arrow.
    wb = ReportWorkbook()
    wb.add_sheet(SheetSpec(title="S", headers=["🥼🥼"], rows=[["1"]]))
    ws = _read(wb.to_bytes())["S"]
    # 2 emoji (×2 = 4) + arrow (3) + padding (2) = 9
    assert ws.column_dimensions["A"].width >= 8
