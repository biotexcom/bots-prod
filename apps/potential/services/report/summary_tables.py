"""Sheet-1 summary tables for the .xlsx (docs/system/apps/qa/report.md
§«The build pipeline»). Each cell = the number of DISTINCT girls who
had that event in the window (NOT an event count). Column order = funnel
progression with ✈️ Вылет LAST (decision 2). State-at-window-end columns
(🆕/🔖) read the folded `CandidateRow` (reuse the fold). 🛫 counts `flown` OR
`contact_joined_program` (FIX #3); 💊 Перестала
counts MANUAL/global stops only (auto-trigger = progress, never a stumble)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import (
    CardMode,
    EventType,
    PriorityGroup,
    ProgramType,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.report import ReportContactRow
from apps.potential.services.report import event_query as eq
from apps.potential.services.report.contact_fold import fold_report_contact
from apps.potential.services.report.enums import (
    ExitColumn,
    FailureColumn,
    FunnelColumn,
    ProgramColumn,
)
from apps.potential.services.report.templates.detail import DetailTemplates
from apps.potential.services.report.templates.summary import SummaryTemplates
from libs.reporting.workbook import SheetSpec

type _Grouped = dict[str, list[tuple[ReportContactRow, list[CandidateEvent]]]]
type _Window = tuple[date, date]


@dataclass(frozen=True, slots=True)
class Table:
    headers: list[str]
    rows: list[list[object]]  # one per manager + a trailing Итого row

    def __post_init__(self) -> None:
        # Enforce the column-count invariant at construction (where the data is
        # born), not three layers downstream in the workbook's ragged-row guard:
        # a mismatched row silently mis-aligns analytics columns otherwise.
        width = len(self.headers)
        for i, row in enumerate(self.rows):
            if len(row) != width:
                raise ValueError(
                    f"Table row {i} has {len(row)} cells, expected {width} "
                    f"(headers={self.headers})"
                )


@dataclass(frozen=True, slots=True)
class SummaryTables:
    funnel: Table
    failures: Table
    exits: Table
    sources: Table
    programs: Table


# Funnel/failure columns are report-LOCAL enums (apps.potential.services.report.enums);
# member order == displayed column order; each column's RU/UZ header has ONE
# source in templates.summary keyed by the enum (no duplicated RU copy here).
_FUNNEL_COLS: tuple[FunnelColumn, ...] = tuple(FunnelColumn)
_FAILURE_COLS: tuple[FailureColumn, ...] = tuple(FailureColumn)
_EXIT_COLS: tuple[ExitColumn, ...] = tuple(ExitColumn)
_PROGRAM_COLS: tuple[ProgramColumn, ...] = tuple(ProgramColumn)


def _funnel_flags(
    win: list[CandidateEvent], folded: CandidateRow
) -> dict[FunnelColumn, bool]:
    return {
        FunnelColumn.NEW: folded.priority_group == PriorityGroup.NEW,
        FunnelColumn.BOOKMARK: folded.card_mode == CardMode.OTHER_ACTIVE,
        FunnelColumn.PERIOD: eq.scheduled(win, "period_waiting"),
        FunnelColumn.COKE: eq.scheduled(win, "coke_course"),
        # 1d §D-4.4: the lab-collected close counts alongside the legacy
        # manual submit — brain-era girls must not vanish from the funnel.
        FunnelColumn.ANALYSES: eq.has(win, EventType.ANALYSIS_SUBMITTED)
        or eq.has(win, EventType.ANALYSES_COLLECTED),
        FunnelColumn.TREATMENT: eq.scheduled(win, "treatment"),
        FunnelColumn.DOCTOR_1: any(
            e.event_type == EventType.ANALYSIS_RESULT
            and e.payload.get("verdict") in ("ok", "treatment_needed")
            for e in win
        )
        or any(  # ф4 C15: the conveyor girl reaches the stage at dispatch
            e.event_type == EventType.SENT_TO_DOCTOR
            and e.payload.get("duty") == "surrogate_verdict"
            for e in win
        ),
        FunnelColumn.DOCTOR_2: eq.scheduled(win, "doctor_2nd")
        or any(
            e.event_type == EventType.SENT_TO_DOCTOR
            and e.payload.get("duty") == "donor_verdict"
            for e in win
        ),
        FunnelColumn.DIF: eq.has(win, EventType.DIF_INJECTED),
        FunnelColumn.FLIGHT_RESCHED: eq.has(win, EventType.FLIGHT_RESCHEDULED),
        FunnelColumn.FLOWN: eq.has(win, EventType.FLOWN)
        or eq.has(win, EventType.CONTACT_JOINED_PROGRAM),
    }


def _failure_flags(win: list[CandidateEvent]) -> dict[FailureColumn, bool]:
    coke_manual_stop = any(
        e.event_type == EventType.ACTION_CANCELLED
        and e.payload.get("reason_code") == "stopped_coke"
        and not e.payload.get("auto_trigger")
        for e in win
    )
    return {
        FailureColumn.CANCELLED: eq.cancelled(win, "other_cancelled"),
        FailureColumn.PERIOD_REFUSED: eq.cancelled(win, "period_cancelled"),
        FailureColumn.COKE_STOPPED: coke_manual_stop,
        FailureColumn.NO_SHOW: eq.cancelled(win, "no_show"),
        FailureColumn.NOT_TREATED: eq.cancelled(win, "not_treated"),
        FailureColumn.REJECTED: any(
            e.event_type == EventType.ANALYSIS_RESULT
            and e.payload.get("verdict") == "rejected"
            for e in win
        ),
        FailureColumn.DONOR_REJECTED: any(
            e.event_type == EventType.ANALYSIS_DONOR_RESULT
            and e.payload.get("verdict") == "rejected"
            for e in win
        ),
        FailureColumn.DIF_SKIPPED: eq.has(win, EventType.DIF_SKIPPED),
        FailureColumn.NOT_FLOWN: eq.has(win, EventType.NOT_FLOWN),
    }


def _conv(flown: int, entered: int) -> str:
    return f"{round(100 * flown / entered)}%" if entered else "—"


def summary_to_sheets(tables: SummaryTables) -> list[SheetSpec]:
    """One sheet per summary table; the first is «📊 Сводка» (the headline
    funnel) so the workbook opens on it (docs/system/apps/qa/report.md
    §«The build pipeline»; the SheetSpec model is one-header-per-sheet, so the
    5 tables become 5 sheets rather than stacked on a single sheet)."""
    titled = [
        (SummaryTemplates.summary_sheet_title(), tables.funnel),
        (SummaryTemplates.failures_sheet_title(), tables.failures),
        (SummaryTemplates.exits_sheet_title(), tables.exits),
        (SummaryTemplates.sources_sheet_title(), tables.sources),
        (SummaryTemplates.programs_sheet_title(), tables.programs),
    ]
    return [
        SheetSpec(
            title=title,
            headers=table.headers,
            rows=table.rows,
            bold_columns=frozenset({0}),  # Менеджер / Источник column
        )
        for title, table in titled
    ]


def build_summary_tables(  # noqa: C901, PLR0915
    grouped: _Grouped,
    *,
    window: _Window,
    folded: dict[int, CandidateRow] | None = None,
) -> SummaryTables:
    end = window[1]
    funnel_rows: list[list[object]] = []
    failure_rows: list[list[object]] = []
    exit_rows: list[list[object]] = []
    program_rows: list[list[object]] = []
    src_counts: dict[str, list[int]] = {}  # source token → [entered, flown]

    f_tot = dict.fromkeys(_FUNNEL_COLS, 0)
    entered_tot = 0
    fail_tot = dict.fromkeys(_FAILURE_COLS, 0)
    exit_tot = dict.fromkeys(_EXIT_COLS, 0)
    prog_tot = dict.fromkeys(_PROGRAM_COLS, 0)

    for manager, items in grouped.items():
        f_row = dict.fromkeys(_FUNNEL_COLS, 0)
        entered = 0
        fail_row = dict.fromkeys(_FAILURE_COLS, 0)
        ex = dict.fromkeys(_EXIT_COLS, 0)
        prog = dict.fromkeys(_PROGRAM_COLS, 0)
        for contact, events in items:
            win = eq.in_window(events, window)
            folded_row = (
                folded[contact.id]
                if folded is not None
                else fold_report_contact(contact, events, end)
            )
            entered_now = eq.has(win, EventType.ADDED_TO_PIPELINE)
            if entered_now:
                entered += 1
            ff = _funnel_flags(win, folded_row)
            for fcol, f_hit in ff.items():
                f_row[fcol] += int(f_hit)
            for xcol, x_hit in _failure_flags(win).items():
                fail_row[xcol] += int(x_hit)
            archived = eq.has(win, EventType.CONTACT_ARCHIVED)
            returned = eq.has(win, EventType.CONTACT_RETURNED_TO_QUEUE)
            if archived or returned:
                ex[ExitColumn.LEFT] += 1
            ex[ExitColumn.ARCHIVED] += int(archived)
            ex[ExitColumn.RETURNED] += int(returned)
            ex[ExitColumn.REASSIGNED] += int(eq.has(win, EventType.CONTACT_REASSIGNED))
            prog[_program_col(contact.program_type)] += 1
            src = DetailTemplates.source_token(
                contact.source,
                manually_added=eq.disposition(events) == "manually_added",
            )
            bucket = src_counts.setdefault(src, [0, 0])
            if entered_now:
                bucket[0] += 1
            if ff[FunnelColumn.FLOWN]:
                bucket[1] += 1

        flown = f_row[FunnelColumn.FLOWN]
        funnel_rows.append(
            [manager, entered, *[f_row[c] for c in _FUNNEL_COLS], _conv(flown, entered)]
        )
        failure_rows.append([manager, *[fail_row[c] for c in _FAILURE_COLS]])
        exit_rows.append([manager, *[ex[c] for c in _EXIT_COLS]])
        program_rows.append([manager, *[prog[c] for c in _PROGRAM_COLS]])
        entered_tot += entered
        for fc in _FUNNEL_COLS:
            f_tot[fc] += f_row[fc]
        for xc in _FAILURE_COLS:
            fail_tot[xc] += fail_row[xc]
        for ec in _EXIT_COLS:
            exit_tot[ec] += ex[ec]
        for pc in _PROGRAM_COLS:
            prog_tot[pc] += prog[pc]

    total = SummaryTemplates.total_row()
    funnel_rows.append(
        [
            total,
            entered_tot,
            *[f_tot[c] for c in _FUNNEL_COLS],
            _conv(f_tot[FunnelColumn.FLOWN], entered_tot),
        ]
    )
    failure_rows.append([total, *[fail_tot[c] for c in _FAILURE_COLS]])
    exit_rows.append([total, *[exit_tot[c] for c in _EXIT_COLS]])
    program_rows.append([total, *[prog_tot[c] for c in _PROGRAM_COLS]])

    source_rows: list[list[object]] = [
        [src, n[0], n[1], _conv(n[1], n[0])] for src, n in src_counts.items()
    ]
    src_entered = sum(n[0] for n in src_counts.values())
    src_flown = sum(n[1] for n in src_counts.values())
    source_rows.append([total, src_entered, src_flown, _conv(src_flown, src_entered)])

    mgr, entered_h, conv_h, flew_h = (
        SummaryTemplates.manager_col(),
        SummaryTemplates.entered_col(),
        SummaryTemplates.conv_col(),
        SummaryTemplates.flew_col(),
    )
    return SummaryTables(
        funnel=Table(
            headers=[
                mgr,
                entered_h,
                *[SummaryTemplates.funnel_label(c) for c in _FUNNEL_COLS],
                conv_h,
            ],
            rows=funnel_rows,
        ),
        failures=Table(
            headers=[
                mgr,
                *[SummaryTemplates.failure_label(c) for c in _FAILURE_COLS],
            ],
            rows=failure_rows,
        ),
        exits=Table(
            headers=[mgr, *[SummaryTemplates.exit_label(c) for c in _EXIT_COLS]],
            rows=exit_rows,
        ),
        sources=Table(
            headers=[SummaryTemplates.source_col(), entered_h, flew_h, conv_h],
            rows=source_rows,
        ),
        programs=Table(
            headers=[mgr, *[SummaryTemplates.program_label(c) for c in _PROGRAM_COLS]],
            rows=program_rows,
        ),
    )


def _program_col(program_type: ProgramType | None) -> ProgramColumn:
    match program_type:
        case ProgramType.SURROGATE:
            return ProgramColumn.SURROGATE
        case ProgramType.DONOR:
            return ProgramColumn.DONOR
        case ProgramType.SURROGATE_DONOR:
            return ProgramColumn.SURROGATE_DONOR
        case None:
            return ProgramColumn.NONE
