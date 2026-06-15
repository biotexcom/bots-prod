"""Generic .xlsx scaffolding shared by every report (Потенциальные now, Обзвон
in MCP2). Reports differ only in COLUMNS/ROWS, not formatting: freeze header,
autofilter, autosize >= header, wrap chosen long columns, emoji icons stay
in-cell. CPU-bound — callers wrap `to_bytes()` in asyncio.to_thread."""

from __future__ import annotations

import io
from dataclasses import dataclass, field

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

# A clear rule above a row (separates one group from the next) + a light-green
# fill (marks a row touched today).
_SEPARATOR_BORDER = Border(top=Side(style="medium", color="808080"))
_TODAY_FILL = PatternFill("solid", fgColor="E2F0D9")
_BOLD_INLINE = InlineFont(b=True)


def _markdown_richtext(text: str) -> CellRichText | str:
    """Render `**bold**` markers as real bold runs and drop the markers. Returns
    a plain str when there is nothing to bold (no balanced markers)."""
    parts = text.split("**")
    if len(parts) < 3:  # no balanced pair → just strip any stray markers
        return text.replace("**", "")
    blocks: list[str | TextBlock] = []
    for i, seg in enumerate(parts):
        if not seg:
            continue
        blocks.append(TextBlock(_BOLD_INLINE, seg) if i % 2 else seg)
    return CellRichText(blocks)


# Chosen readability cap on a column width unit (Excel's own hard cap is 255).
_MAX_WIDTH: float = 80.0
_WRAP_WIDTH: float = 60.0
_PADDING: float = 2.0
# The header row carries an autofilter ▼ dropdown that eats ~3 width units of
# visible header space — reserve it so a worded header never clips.
_FILTER_ARROW: float = 3.0
# Combining marks that render zero-width (ZWJ / emoji variation selectors) — do
# not count toward a cell's display width.
_ZERO_WIDTH = frozenset({"\u200d", "\ufe0f", "\ufe0e"})


# Emoji variation selectors: a BMP symbol + VS16 (e.g. ↩️ ✈️ ⚠️) asks for the
# colour-emoji glyph, which many spreadsheet fonts lack → it renders as tofu
# boxes. Dropping the selector falls back to the plain text glyph (↩ ✈ ⚠), which
# every font has. Supplementary-plane emoji (🗑 🔄 💊 …) carry no selector and are
# untouched. Source icons stay unchanged — only the Excel cell text is normalized.
_VARIATION_SELECTORS = frozenset({"\ufe0e", "\ufe0f"})


def _clean(value: object) -> object:
    """Make a cell safe for openpyxl + portable across fonts: strip control
    chars it rejects (a girl's free-text note can carry them) and emoji
    variation selectors that render as tofu in spreadsheet fonts."""
    if isinstance(value, str):
        stripped = ILLEGAL_CHARACTERS_RE.sub("", value)
        return "".join(c for c in stripped if c not in _VARIATION_SELECTORS)
    return value


def _display_width(value: object) -> int:
    """Visual width of a cell in Excel column units. Emoji / symbols render about
    twice as wide as the unit assumes (a `len()`-based size leaves emoji headers
    squished), so count them as 2; zero-width combining marks count as 0. A
    `**bold**` marker is rendering, not width, so it is dropped."""
    width = 0
    for ch in str(value).replace("**", ""):
        if ch in _ZERO_WIDTH:
            continue
        width += 2 if ord(ch) >= 0x2190 else 1  # arrows/symbols/emoji block start
    return width


def _line_width(value: object) -> int:
    """Width of the LONGEST line of a multi-line cell (for wrap-text columns)."""
    return max((_display_width(line) for line in str(value).split("\n")), default=0)


@dataclass(frozen=True, slots=True)
class SheetSpec:
    title: str
    headers: list[str]
    rows: list[list[object]]
    wrap_columns: frozenset[int] = field(default_factory=frozenset)  # 0-based indices
    bold_columns: frozenset[int] = field(default_factory=frozenset)  # data cells bold
    separator_rows: frozenset[int] = field(default_factory=frozenset)  # rule above
    highlight_rows: frozenset[int] = field(default_factory=frozenset)  # light green
    # ^ separator_rows / highlight_rows are 0-based DATA row indices (data row 0 =
    #   the first row under the header)
    rich_text_columns: frozenset[int] = field(default_factory=frozenset)  # **bold**
    bold_cells: frozenset[tuple[int, int]] = field(default_factory=frozenset)
    # ^ bold_cells = (0-based data row, 0-based column) cells to bold individually
    wrap_text_columns: frozenset[int] = field(default_factory=frozenset)
    # ^ wrap_text_columns = wrap on (so a "\n" shows two lines), width auto-fit to
    #   the LONGEST line (unlike wrap_columns, which forces the wide note width)


class ReportWorkbook:
    __slots__ = ("_first", "_wb")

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
        width = len(spec.headers)
        ws.append([_clean(h) for h in spec.headers])
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for i, row in enumerate(spec.rows):
            if len(row) != width:
                # A ragged row means data lands under the wrong header — a silent
                # analytics corruption. Fail loudly instead.
                raise ValueError(
                    f"sheet {spec.title!r} row {i} has {len(row)} cells, "
                    f"expected {width}"
                )
            ws.append([self._cell(c, col, spec) for col, c in enumerate(row)])
        ws.freeze_panes = "A2"
        last_col = get_column_letter(len(spec.headers))
        ws.auto_filter.ref = f"A1:{last_col}{ws.max_row}"
        self._size_columns(ws, spec)
        self._apply_bold(ws, spec)
        self._apply_row_styles(ws, spec)

    @staticmethod
    def _cell(value: object, col: int, spec: SheetSpec) -> object:
        cleaned = _clean(value)
        if col in spec.rich_text_columns and isinstance(cleaned, str):
            return _markdown_richtext(cleaned)
        return cleaned

    @staticmethod
    def _apply_bold(ws: Worksheet, spec: SheetSpec) -> None:
        # Bold the DATA cells of chosen columns (the header row is already bold)
        # plus any individually-listed cells.
        bold = Font(bold=True)
        for idx in spec.bold_columns:
            for cell in ws[get_column_letter(idx + 1)][1:]:
                cell.font = bold
        for r, c in spec.bold_cells:
            ws.cell(row=r + 2, column=c + 1).font = bold

    @staticmethod
    def _apply_row_styles(ws: Worksheet, spec: SheetSpec) -> None:
        # A rule above each group's first row + a light-green fill on today's
        # rows. Data row 0 → Excel row 2 (the header is row 1). Independent of
        # font/alignment, so it composes with bold/wrap columns.
        ncols = len(spec.headers)
        for idx in spec.separator_rows:
            for col in range(1, ncols + 1):
                ws.cell(row=idx + 2, column=col).border = _SEPARATOR_BORDER
        for idx in spec.highlight_rows:
            for col in range(1, ncols + 1):
                ws.cell(row=idx + 2, column=col).fill = _TODAY_FILL

    def _size_columns(self, ws: Worksheet, spec: SheetSpec) -> None:
        for idx, header in enumerate(spec.headers):
            col = get_column_letter(idx + 1)
            if idx in spec.wrap_columns:
                ws.column_dimensions[col].width = _WRAP_WIDTH
                for cell in ws[col][1:]:
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                continue
            wrap = idx in spec.wrap_text_columns
            if wrap:  # wrap on so "\n" shows; width fits the LONGEST line
                for cell in ws[col][1:]:
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
            content_max = max(
                (_line_width(r[idx]) for r in spec.rows if idx < len(r)),
                default=0,
            )
            # The header reserves the filter-arrow space; content does not.
            header_w = _display_width(header) + _FILTER_ARROW
            width = min(_MAX_WIDTH, max(header_w, content_max) + _PADDING)
            ws.column_dimensions[col].width = width

    def to_bytes(self) -> bytes:
        buf = io.BytesIO()
        self._wb.save(buf)
        return buf.getvalue()


def _safe_title(title: str) -> str:
    cleaned = "".join(c for c in title if c not in r"[]:*?/\\")
    return cleaned[:31]
