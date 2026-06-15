from __future__ import annotations

import io

import openpyxl

from libs.excel.workbook import ReportWorkbook, SheetSpec


def _read(data: bytes) -> openpyxl.Workbook:
    return openpyxl.load_workbook(io.BytesIO(data))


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
