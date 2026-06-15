"""Generic .xlsx scaffolding shared by every report (Потенциальные now, Обзвон
in MCP2). Reports differ only in COLUMNS/ROWS, not formatting: freeze header,
autofilter, autosize >= header, wrap chosen long columns, emoji icons stay
in-cell. CPU-bound — callers wrap `to_bytes()` in asyncio.to_thread."""

from __future__ import annotations

import io
from dataclasses import dataclass, field

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

# Excel hard cap on a column width unit.
_MAX_WIDTH: float = 80.0
_WRAP_WIDTH: float = 60.0
_PADDING: float = 2.0


@dataclass(frozen=True, slots=True)
class SheetSpec:
    title: str
    headers: list[str]
    rows: list[list[object]]
    wrap_columns: frozenset[int] = field(default_factory=frozenset)  # 0-based indices


class ReportWorkbook:
    __slots__ = ("_wb", "_first")

    def __init__(self) -> None:
        self._wb = Workbook()
        self._first = True

    def add_sheet(self, spec: SheetSpec) -> None:
        # openpyxl titles cap at 31 chars and forbid []:*?/\ — sanitize.
        title = _safe_title(spec.title)
        if self._first:
            ws = self._wb.active
            assert ws is not None  # a fresh Workbook always has an active sheet
            ws.title = title
            self._first = False
        else:
            ws = self._wb.create_sheet(title=title)
        self._fill(ws, spec)

    def _fill(self, ws: Worksheet, spec: SheetSpec) -> None:
        ws.append(spec.headers)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for row in spec.rows:
            ws.append(row)
        ws.freeze_panes = "A2"
        last_col = get_column_letter(len(spec.headers))
        ws.auto_filter.ref = f"A1:{last_col}{ws.max_row}"
        self._size_columns(ws, spec)

    def _size_columns(self, ws: Worksheet, spec: SheetSpec) -> None:
        for idx, header in enumerate(spec.headers):
            col = get_column_letter(idx + 1)
            if idx in spec.wrap_columns:
                ws.column_dimensions[col].width = _WRAP_WIDTH
                for cell in ws[col][1:]:
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                continue
            content_max = max(
                (len(str(r[idx])) for r in spec.rows if idx < len(r)),
                default=0,
            )
            width = min(_MAX_WIDTH, max(len(header), content_max) + _PADDING)
            ws.column_dimensions[col].width = width

    def to_bytes(self) -> bytes:
        buf = io.BytesIO()
        self._wb.save(buf)
        return buf.getvalue()


def _safe_title(title: str) -> str:
    cleaned = "".join(c for c in title if c not in r"[]:*?/\\")
    return cleaned[:31]
