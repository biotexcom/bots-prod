"""Deterministic Потенциальные report builder. Reuses the fold + the screen
icon/status/label sources (never re-derives). One DB pull, no N+1; the CPU-bound
fold+workbook runs in asyncio.to_thread so the event loop never blocks. APP-scoped
(pool only) so BOTH the button handler and the MCP tool reach it."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import structlog
from openpyxl.utils.exceptions import IllegalCharacterError

from libs.excel import ReportWorkbook, SheetSpec
from libs.i18n import _t, current_lang
from potential.errors import ReportBuildError
from potential.models.candidate_event import CandidateEvent
from potential.models.list_page import CandidateRow
from potential.models.report import ReportContactRow, ReportFile
from potential.repositories.protocols import EventBulkReader, ReportContactsReader
from potential.services.report.contact_fold import fold_report_contact
from potential.services.report.detailed_rows import build_detail_rows, rows_to_cells
from potential.services.report.display_tokens import COLUMN_COUNT, column_headers
from potential.services.report.girl_sort import sort_report_items
from potential.services.report.summary_tables import (
    build_summary_tables,
    summary_to_sheets,
)

# Infra/render failures wrapped at the service boundary into ReportBuildError
# (mirrors ReassignService/ArchiveWriteError). Bugs (KeyError/TypeError/…) are
# NOT wrapped — they propagate to the middleware/error topic as real defects.
_BUILD_ERRORS = (
    asyncpg.PostgresError,
    asyncpg.InterfaceError,
    OSError,
    IllegalCharacterError,
)

logger = structlog.get_logger(__name__)

type _Item = tuple[ReportContactRow, list[CandidateEvent]]
type _Grouped = dict[str, list[_Item]]


class PipelineReportService:
    __slots__ = ("_events_repo", "_report_repo")

    def __init__(
        self,
        *,
        report_repo: ReportContactsReader,
        events_repo: EventBulkReader,
    ) -> None:
        self._report_repo = report_repo
        self._events_repo = events_repo

    async def _pull(
        self, start: date, end: date
    ) -> tuple[list[ReportContactRow], dict[int, list[CandidateEvent]]]:
        contacts = await self._report_repo.get_report_contacts(start, end)
        if not contacts:
            return [], {}
        events = await self._events_repo.get_batch_for_contacts(
            [c.id for c in contacts]
        )
        return contacts, events

    @staticmethod
    def _group(
        contacts: list[ReportContactRow], events: dict[int, list[CandidateEvent]]
    ) -> _Grouped:
        grouped: _Grouped = {}
        for c in contacts:
            grouped.setdefault(c.manager_name, []).append((c, events.get(c.id, [])))
        return grouped

    async def build_file(
        self, start: date, end: date, *, kind: str
    ) -> ReportFile | None:
        try:
            contacts, events = await self._pull(start, end)
            if not contacts:
                logger.info("report_empty", start=str(start), end=str(end))
                return None
            grouped = self._group(contacts, events)
            # CPU-bound fold + workbook off the event loop (contextvars copied).
            data = await asyncio.to_thread(self._render_workbook, grouped, start, end)
        except _BUILD_ERRORS as e:
            raise ReportBuildError("failed to build pipeline report") from e
        report = ReportFile(filename=_filename(kind, start, end), data=data)
        logger.info(
            "report_built",
            start=str(start),
            end=str(end),
            girls_count=len(contacts),
            managers_count=len(grouped),
            size_bytes=len(report.data),
        )
        return report

    def _render_workbook(self, grouped: _Grouped, start: date, end: date) -> bytes:
        # Fold each girl ONCE (design §7); the sort/detail/summary builders reuse
        # this map instead of re-folding (3×→1×). The fold is deterministic and
        # CandidateRow is a frozen read model → byte-identical output.
        folded_by_id: dict[int, CandidateRow] = {
            contact.id: fold_report_contact(contact, evs, end)
            for items in grouped.values()
            for contact, evs in items
        }
        wb = ReportWorkbook()
        tables = build_summary_tables(grouped, window=(start, end), folded=folded_by_id)
        for spec in summary_to_sheets(tables):
            wb.add_sheet(spec)
        # A leading «№» column numbers the girls, shifting the 14 detail columns
        # right by one: Действие → 6, Полный текст → last (COLUMN_COUNT).
        headers = ["№", *column_headers()]
        num_col, name_col, action_col, fulltext_col = 0, 1, 6, COLUMN_COUNT
        today = f"{end:%d.%m}"  # a step Created or Closed on the window's last day
        for name, items in grouped.items():
            rows: list[list[object]] = []
            separators: set[int] = set()
            highlights: set[int] = set()
            for girl_no, (contact, evs) in enumerate(
                sort_report_items(items, now=end, folded=folded_by_id), start=1
            ):
                girl_rows = build_detail_rows(
                    contact, evs, now=end, folded=folded_by_id[contact.id]
                )
                base = len(rows)
                if base:  # a rule between girls (not above the first)
                    separators.add(base)
                for j, (ro, cells) in enumerate(
                    zip(girl_rows, rows_to_cells(girl_rows), strict=True)
                ):
                    rows.append([str(girl_no) if j == 0 else "", *cells])
                    if today in (ro.created, ro.closed):
                        highlights.add(base + j)
            wb.add_sheet(
                SheetSpec(
                    title=f"👤 {name}",
                    headers=headers,
                    rows=rows,
                    wrap_columns=frozenset({fulltext_col}),  # Полный текст (wide)
                    wrap_text_columns=frozenset({action_col}),  # Действие (\n)
                    bold_columns=frozenset({num_col, name_col}),  # № + Девушка
                    # Action + Full-text carry **bold** markers (repeat/supplement
                    # word, note emphasis).
                    rich_text_columns=frozenset({action_col, fulltext_col}),
                    separator_rows=frozenset(separators),
                    highlight_rows=frozenset(highlights),
                )
            )
        return wb.to_bytes()

    async def compact_data(self, start: date, end: date) -> dict[str, Any]:
        """Compact mode for the free-text path: per-manager → per-girl folded
        state (name, stage, status, program, notes). JSON for Claude to narrate
        — NOT the .xlsx, NOT raw events (protects the Agent SDK pool)."""
        try:
            contacts, events = await self._pull(start, end)
        except _BUILD_ERRORS as e:
            raise ReportBuildError("failed to read pipeline data") from e
        grouped = self._group(contacts, events)
        out: dict[str, Any] = {}
        for name, items in grouped.items():
            out[name] = [_compact_girl(c, evs, end) for c, evs in items]
        return out


def _compact_girl(
    contact: ReportContactRow, events: list[CandidateEvent], end: date
) -> dict[str, Any]:
    folded = fold_report_contact(contact, events, end)
    note_key = "full_uz" if current_lang() == "uz" else "full_ru"
    notes = [
        str(e.payload.get(note_key) or e.payload.get("full_ru"))
        for e in events
        if e.payload.get(note_key) or e.payload.get("full_ru")
    ]
    return {
        "name": contact.name or "—",
        "stage": folded.priority_group.name.lower(),
        "status": _compact_status(folded),
        "program": contact.program_type or "—",
        "notes": notes[-3:],  # lean: at most the 3 latest notes
    }


def _compact_status(folded: CandidateRow) -> str:
    from potential.models.enums import CardMode

    if folded.card_mode == CardMode.IN_PROGRAM:
        return "in_program"
    if folded.card_mode == CardMode.REJECTED:
        return "rejected"
    return str(folded.card_mode.value)


def _filename(kind: str, start: date, end: date) -> str:
    stem = _t(ru="Потенциальные", uz="Potensial")
    if kind in ("this_month", "last_month"):
        return f"{stem}_{start:%Y-%m}.xlsx"
    if start == end:
        return f"{stem}_{start:%Y-%m-%d}.xlsx"
    return f"{stem}_{start:%Y-%m-%d}_{end:%d}.xlsx"
