"""Deterministic Потенциальные report builder. Reuses the fold + the screen
icon/status/label sources (never re-derives). One DB pull, no N+1; the CPU-bound
fold+workbook runs in asyncio.to_thread so the event loop never blocks. APP-scoped
(pool only) so BOTH the button handler and the MCP tool reach it."""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

import asyncpg
import structlog
from openpyxl.utils.exceptions import IllegalCharacterError

from apps.potential.errors import ReportBuildError
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import ProgramType
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.report import ReportContactRow, ReportFile
from apps.potential.repositories.protocols import EventBulkReader, ReportContactsReader
from apps.potential.services.report import event_query as eq
from apps.potential.services.report.contact_fold import fold_report_contact
from apps.potential.services.report.detailed_rows import (
    build_detail_rows,
    rows_to_cells,
)
from apps.potential.services.report.display_tokens import (
    COLUMN_COUNT,
    DASH,
    column_headers,
    program_token,
    source_token,
)
from apps.potential.services.report.enums import FunnelColumn
from apps.potential.services.report.girl_sort import (
    NowBucket,
    is_overdue,
    now_bucket,
    sort_report_items,
)
from apps.potential.services.report.summary_tables import (
    SummaryTables,
    Table,
    build_summary_tables,
    summary_to_sheets,
)
from apps.potential.services.report.templates.summary import SummaryTemplates
from libs.core.i18n import _t
from libs.reporting.workbook import ReportWorkbook, SheetSpec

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


@dataclass(frozen=True, slots=True, kw_only=True)
class ManagerCounts:
    """One manager's counts for the assistant. `now` = current-stage snapshot
    (human label → count); `period` = the window funnel row (header → value; the
    «Менеджер» key is dropped, and «Конв.» is a percent string — or «—» when
    nobody entered). Typed, NOT dict[str, Any]."""

    now: dict[str, int]
    period: dict[str, object]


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

    async def compact_data(
        self,
        start: date,
        end: date,
        *,
        manager: str | None = None,
        name: str | None = None,
        only_overdue: bool = False,
        only_donors: bool = False,
    ) -> dict[str, Any]:
        """Free-text path data (§11.3): the SAME content the .xlsx is built from
        — per-girl chain (the detailed rows) + per-manager summary numbers —
        grouped per manager, REUSING the fold + event_query + build_detail_rows +
        build_summary_tables (no parallel extractor). Optional scope filters keep
        the Agent-SDK token draw bounded; Claude passes the NARROWEST scope that
        answers the question."""
        try:
            contacts, events = await self._pull(start, end)
        except _BUILD_ERRORS as e:
            raise ReportBuildError("failed to read pipeline data") from e
        grouped = self._group(contacts, events)
        # Fold each girl ONCE (design §7) — reused by the filters, the chain, and
        # the summary below.
        folded_by_id: dict[int, CandidateRow] = {
            contact.id: fold_report_contact(contact, evs, end)
            for items in grouped.values()
            for contact, evs in items
        }
        scoped = _apply_scope(
            grouped,
            folded_by_id,
            end,
            manager=manager,
            name=name,
            only_overdue=only_overdue,
            only_donors=only_donors,
        )
        tables = (
            build_summary_tables(scoped, window=(start, end), folded=folded_by_id)
            if scoped
            else None
        )
        out: dict[str, Any] = {}
        for mgr_name, items in scoped.items():
            girls = [
                {
                    "name": contact.name or DASH,
                    "source": source_token(
                        contact.source,
                        manually_added=eq.disposition(evs) == "manually_added",
                    ),
                    "entered": _fmt_date(
                        contact.pipeline_added_at.date()
                        if contact.pipeline_added_at
                        else None
                    ),
                    "program": program_token(contact.program_type),
                    "chain": [
                        asdict(r)
                        for r in build_detail_rows(
                            contact, evs, now=end, folded=folded_by_id[contact.id]
                        )
                    ],
                }
                for contact, evs in items
            ]
            out[mgr_name] = {
                "girls": girls,
                "summary": _summary_for_manager(tables, mgr_name),
            }
        logger.info(
            "report_data_pulled",
            start=str(start),
            end=str(end),
            manager=manager,
            name=name,
            only_overdue=only_overdue,
            only_donors=only_donors,
            managers=len(out),
            girls=sum(len(m["girls"]) for m in out.values()),
        )
        return out

    async def compact_counts(self, start: date, end: date) -> dict[str, ManagerCounts]:
        """Ready per-manager stage counts for the assistant (~300 tokens): the
        model READS the numbers instead of counting per-girl chains. ONE pull,
        fold-once, CPU work in a thread. Lists EVERY active manager (roster
        union + zero-fill) so name-resolution never falsely fails and "0" is
        answerable. NO scope filters — counts are always all-managers."""
        try:
            contacts, events = await self._pull(start, end)
            roster = await self._report_repo.get_active_manager_names()
            # CPU-bound fold + summary off the event loop (contextvars copied).
            # INSIDE the try (mirrors build_file) so a _BUILD_ERRORS-class failure
            # raised during compute (e.g. IllegalCharacterError) is wrapped too.
            counts = await asyncio.to_thread(
                self._compute_counts, contacts, events, start, end, roster
            )
        except _BUILD_ERRORS as e:
            raise ReportBuildError("failed to read pipeline counts") from e
        logger.info(
            "report_counts_pulled",
            start=str(start),
            end=str(end),
            managers=len(counts),
            girls=len(contacts),
        )
        return counts

    def _compute_counts(
        self,
        contacts: list[ReportContactRow],
        events: dict[int, list[CandidateEvent]],
        start: date,
        end: date,
        roster: list[str],
    ) -> dict[str, ManagerCounts]:
        grouped = self._group(contacts, events)
        folded_by_id: dict[int, CandidateRow] = {
            contact.id: fold_report_contact(contact, evs, end)
            for items in grouped.values()
            for contact, evs in items
        }
        tables = build_summary_tables(grouped, window=(start, end), folded=folded_by_id)
        funnel_headers = tables.funnel.headers[1:]  # drop «Менеджер»
        conv = SummaryTemplates.conv_col()
        zero_funnel: dict[str, object] = {
            h: ("—" if h == conv else 0) for h in funnel_headers
        }
        out: dict[str, ManagerCounts] = {}
        for name in sorted(set(roster) | set(grouped)):
            now = _now_counts(grouped.get(name, []), folded_by_id)
            period = _funnel_row_for(tables, name) or zero_funnel
            out[name] = ManagerCounts(now=now, period=period)
        return out


_DONOR_PROGRAMS = (ProgramType.DONOR, ProgramType.SURROGATE_DONOR)


def _apply_scope(
    grouped: _Grouped,
    folded_by_id: dict[int, CandidateRow],
    end: date,
    *,
    manager: str | None,
    name: str | None,
    only_overdue: bool,
    only_donors: bool,
) -> _Grouped:
    needle = name.casefold() if name else None
    scoped: _Grouped = {}
    for mgr_name, items in grouped.items():
        if manager is not None and mgr_name != manager:
            continue
        kept = [
            (contact, evs)
            for contact, evs in items
            if (needle is None or needle in (contact.name or "").casefold())
            and (not only_overdue or is_overdue(folded_by_id[contact.id], end))
            and (not only_donors or contact.program_type in _DONOR_PROGRAMS)
        ]
        if kept:
            scoped[mgr_name] = kept
    return scoped


def _summary_for_manager(
    tables: SummaryTables | None, manager: str
) -> dict[str, dict[str, object]]:
    """Flatten each summary Table's row for ONE manager into {header: value} —
    the same cells the summary sheets show."""
    if tables is None:
        return {}
    return {
        "funnel": _row_for(tables.funnel, manager),
        "failures": _row_for(tables.failures, manager),
        "exits": _row_for(tables.exits, manager),
        "programs": _row_for(tables.programs, manager),
    }


def _row_for(table: Table, manager: str) -> dict[str, object]:
    for row in table.rows:
        if row and row[0] == manager:
            return dict(zip(table.headers, row, strict=False))
    return {}


def _now_counts(
    items: list[_Item], folded_by_id: dict[int, CandidateRow]
) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for contact, evs in items:
        bucket = now_bucket((contact, evs), folded_by_id[contact.id])
        if bucket is not None:
            counts[_now_label(bucket)] += 1
    return dict(counts)


def _now_label(bucket: FunnelColumn | NowBucket) -> str:
    if bucket is NowBucket.IDLE:
        return SummaryTemplates.idle_label()
    return SummaryTemplates.funnel_label(bucket)  # FunnelColumn → its emoji label


def _funnel_row_for(tables: SummaryTables, manager: str) -> dict[str, object]:
    row = _row_for(tables.funnel, manager)  # {} if she has no girls
    row.pop(SummaryTemplates.manager_col(), None)
    return row


def _fmt_date(d: date | None) -> str:
    return f"{d:%d.%m}" if d is not None else DASH


def _filename(kind: str, start: date, end: date) -> str:
    stem = _t(ru="Потенциальные", uz="Potensial")
    if kind in ("this_month", "last_month"):
        return f"{stem}_{start:%Y-%m}.xlsx"
    if start == end:
        return f"{stem}_{start:%Y-%m-%d}.xlsx"
    return f"{stem}_{start:%Y-%m-%d}_{end:%d}.xlsx"
