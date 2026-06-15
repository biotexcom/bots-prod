"""Sheet-1 summary tables for the .xlsx (manager-pipeline-report.md §«Sheet 1» +
design §«Sheet 1 — the 5 tables»). Each cell = the number of DISTINCT girls who
had that event in the window (NOT an event count). Column order = funnel
progression with ✈️ Вылет LAST (decision 2). State-at-window-end columns
(🆕/🔖) + the per-manager summary line read the folded `CandidateRow` (reuse the
fold). 🛫 counts `flown` OR `contact_joined_program` (FIX #3); 💊 Перестала
counts MANUAL/global stops only (auto-trigger = progress, never a stumble)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from libs.excel import SheetSpec
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import (
    CardMode,
    EventType,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow, ContactRow
from potential.models.period_enums import PeriodKind
from potential.models.report import ReportContactRow
from potential.services.report.display_tokens import (
    CONV_COL_RU,
    ENTERED_COL_RU,
    LEFT_COL_RU,
    MANAGER_COL_RU,
    TOTAL_ROW_RU,
    source_token_ru,
)
from potential.services.track_state.fold import build_candidate_row

type _Grouped = dict[str, list[tuple[ReportContactRow, list[CandidateEvent]]]]
type _Window = tuple[date, date]


@dataclass(frozen=True, slots=True)
class Table:
    headers: list[str]
    rows: list[list[object]]  # one per manager + a trailing Итого row


@dataclass(frozen=True, slots=True)
class SummaryTables:
    funnel: Table
    failures: Table
    exits: Table
    sources: Table
    programs: Table


# Funnel column keys (after Менеджер · Зашло), funnel order, ✈️ Вылет / 🛫 last.
_FUNNEL_COLS: tuple[str, ...] = (
    "🆕", "🔖", "🌙", "💊", "🧪", "🤒", "🥼", "🥼🥼", "💉", "✈️", "🛫 улетели",
)
_FAILURE_COLS: tuple[str, ...] = (
    "🔖 Отменено", "🌙 Отказ", "💊 Перестала", "🧪 Не пришла", "🤒 Не лечилась",
    "🥼 Не подходит", "🥼🥼 Не подходит (донор)", "💉 Не уколола", "✈️ Не улетела",
)


def _in_window(events: list[CandidateEvent], window: _Window) -> list[CandidateEvent]:
    start, end = window
    return [e for e in events if start <= e.created_at.date() <= end]


def _scheduled(events: list[CandidateEvent], kind: str) -> bool:
    return any(
        e.event_type == EventType.ACTION_SCHEDULED and e.payload.get("kind") == kind
        for e in events
    )


def _has(events: list[CandidateEvent], etype: EventType) -> bool:
    return any(e.event_type == etype for e in events)


def _cancelled(events: list[CandidateEvent], reason: str) -> bool:
    return any(
        e.event_type == EventType.ACTION_CANCELLED
        and e.payload.get("reason_code") == reason
        for e in events
    )


def _funnel_flags(
    win: list[CandidateEvent], folded: CandidateRow
) -> dict[str, bool]:
    return {
        "🆕": folded.priority_group == PriorityGroup.NEW,
        "🔖": folded.card_mode == CardMode.OTHER_ACTIVE,
        "🌙": _scheduled(win, "period_waiting"),
        "💊": _scheduled(win, "coke_course"),
        "🧪": _has(win, EventType.ANALYSIS_SUBMITTED),
        "🤒": _scheduled(win, "treatment"),
        "🥼": any(
            e.event_type == EventType.ANALYSIS_RESULT
            and e.payload.get("verdict") in ("ok", "treatment_needed")
            for e in win
        ),
        "🥼🥼": _scheduled(win, "doctor_2nd"),
        "💉": _has(win, EventType.DIF_INJECTED),
        "✈️": _has(win, EventType.FLIGHT_RESCHEDULED),
        "🛫 улетели": _has(win, EventType.FLOWN)
        or _has(win, EventType.CONTACT_JOINED_PROGRAM),
    }


def _failure_flags(win: list[CandidateEvent]) -> dict[str, bool]:
    coke_manual_stop = any(
        e.event_type == EventType.ACTION_CANCELLED
        and e.payload.get("reason_code") == "stopped_coke"
        and not e.payload.get("auto_trigger")
        for e in win
    )
    return {
        "🔖 Отменено": _cancelled(win, "other_cancelled"),
        "🌙 Отказ": _cancelled(win, "period_cancelled"),
        "💊 Перестала": coke_manual_stop,
        "🧪 Не пришла": _cancelled(win, "no_show"),
        "🤒 Не лечилась": _cancelled(win, "not_treated"),
        "🥼 Не подходит": any(
            e.event_type == EventType.ANALYSIS_RESULT
            and e.payload.get("verdict") == "rejected"
            for e in win
        ),
        "🥼🥼 Не подходит (донор)": any(
            e.event_type == EventType.ANALYSIS_DONOR_RESULT
            and e.payload.get("verdict") == "rejected"
            for e in win
        ),
        "💉 Не уколола": _has(win, EventType.DIF_SKIPPED),
        "✈️ Не улетела": _has(win, EventType.NOT_FLOWN),
    }


def _fold(
    contact: ReportContactRow, events: list[CandidateEvent], end: date
) -> CandidateRow:
    return build_candidate_row(
        ContactRow(
            id=contact.id, name=contact.name,
            pipeline_added_at=contact.pipeline_added_at,  # type: ignore[arg-type]
            program_type=contact.program_type,
        ),
        events, now=end,
    )


def _conv(flown: int, entered: int) -> str:
    return f"{round(100 * flown / entered)}%" if entered else "—"


def summary_to_sheets(tables: SummaryTables) -> list[SheetSpec]:
    """One sheet per summary table; the first is «📊 Сводка» (the headline
    funnel) so the workbook opens on it (manager-pipeline-report.md §«Sheet 1»;
    the SheetSpec model is one-header-per-sheet, so the 5 tables become 5
    sheets rather than stacked on a single sheet)."""
    titled = [
        ("📊 Сводка", tables.funnel),
        ("📊 Сбои", tables.failures),
        ("📊 Выход", tables.exits),
        ("📊 Источники", tables.sources),
        ("📊 Программы", tables.programs),
    ]
    return [
        SheetSpec(title=title, headers=table.headers, rows=table.rows)
        for title, table in titled
    ]


def build_summary_tables(grouped: _Grouped, *, window: _Window) -> SummaryTables:
    end = window[1]
    funnel_rows: list[list[object]] = []
    failure_rows: list[list[object]] = []
    exit_rows: list[list[object]] = []
    program_rows: list[list[object]] = []
    src_counts: dict[str, list[int]] = {}  # source token → [entered, flown]

    f_tot = dict.fromkeys(_FUNNEL_COLS, 0)
    entered_tot = 0
    fail_tot = dict.fromkeys(_FAILURE_COLS, 0)
    exit_tot = [0, 0, 0, 0]  # Ушло, 🗑, ↩️, 🔄
    prog_tot = [0, 0, 0, 0]  # 🤰, 🥚, 🤰🥚, — не выбрана

    for manager, items in grouped.items():
        f_row = dict.fromkeys(_FUNNEL_COLS, 0)
        entered = 0
        fail_row = dict.fromkeys(_FAILURE_COLS, 0)
        ex = [0, 0, 0, 0]
        prog = [0, 0, 0, 0]
        for contact, events in items:
            win = _in_window(events, window)
            folded = _fold(contact, events, end)
            if _has(win, EventType.ADDED_TO_PIPELINE):
                entered += 1
            ff = _funnel_flags(win, folded)
            for col, hit in ff.items():
                f_row[col] += int(hit)
            for col, hit in _failure_flags(win).items():
                fail_row[col] += int(hit)
            archived = _has(win, EventType.CONTACT_ARCHIVED)
            returned = _has(win, EventType.CONTACT_RETURNED_TO_QUEUE)
            if archived or returned:
                ex[0] += 1
            ex[1] += int(archived)
            ex[2] += int(returned)
            ex[3] += int(_has(win, EventType.CONTACT_REASSIGNED))
            prog[_program_idx(contact.program_type)] += 1
            src = source_token_ru(
                contact.source,
                manually_added=_disposition(events) == "manually_added",
            )
            bucket = src_counts.setdefault(src, [0, 0])
            if _has(win, EventType.ADDED_TO_PIPELINE):
                bucket[0] += 1
            if ff["🛫 улетели"]:
                bucket[1] += 1

        flown = f_row["🛫 улетели"]
        funnel_rows.append(
            [manager, entered, *[f_row[c] for c in _FUNNEL_COLS], _conv(flown, entered)]
        )
        failure_rows.append([manager, *[fail_row[c] for c in _FAILURE_COLS]])
        exit_rows.append([manager, *ex])
        program_rows.append([manager, *prog])
        entered_tot += entered
        for c in _FUNNEL_COLS:
            f_tot[c] += f_row[c]
        for c in _FAILURE_COLS:
            fail_tot[c] += fail_row[c]
        exit_tot = [a + b for a, b in zip(exit_tot, ex, strict=True)]
        prog_tot = [a + b for a, b in zip(prog_tot, prog, strict=True)]

    funnel_rows.append(
        [TOTAL_ROW_RU, entered_tot, *[f_tot[c] for c in _FUNNEL_COLS],
         _conv(f_tot["🛫 улетели"], entered_tot)]
    )
    failure_rows.append([TOTAL_ROW_RU, *[fail_tot[c] for c in _FAILURE_COLS]])
    exit_rows.append([TOTAL_ROW_RU, *exit_tot])
    program_rows.append([TOTAL_ROW_RU, *prog_tot])

    source_rows: list[list[object]] = [
        [src, n[0], n[1], _conv(n[1], n[0])] for src, n in src_counts.items()
    ]
    src_entered = sum(n[0] for n in src_counts.values())
    src_flown = sum(n[1] for n in src_counts.values())
    source_rows.append([TOTAL_ROW_RU, src_entered, src_flown,
                        _conv(src_flown, src_entered)])

    return SummaryTables(
        funnel=Table(
            headers=[MANAGER_COL_RU, ENTERED_COL_RU, *_FUNNEL_COLS, CONV_COL_RU],
            rows=funnel_rows,
        ),
        failures=Table(headers=[MANAGER_COL_RU, *_FAILURE_COLS], rows=failure_rows),
        exits=Table(
            headers=[MANAGER_COL_RU, LEFT_COL_RU, "🗑 архив", "↩️ в обзвон",
                     "🔄 передано (не потеря)"],
            rows=exit_rows,
        ),
        sources=Table(
            headers=["Источник", ENTERED_COL_RU, "🛫 улетели", CONV_COL_RU],
            rows=source_rows,
        ),
        programs=Table(
            headers=[MANAGER_COL_RU, "🤰 Сурмама", "🥚 Донор", "🤰🥚 Сурмама + донор",
                     "— не выбрана"],
            rows=program_rows,
        ),
    )


def _program_idx(program_type: str | None) -> int:
    return {"surrogate": 0, "donor": 1, "surrogate_donor": 2}.get(program_type or "", 3)


def _disposition(events: list[CandidateEvent]) -> str | None:
    for e in events:
        if e.event_type == EventType.ADDED_TO_PIPELINE:
            return e.payload.get("disposition")
    return None


def manager_summary_line(
    name: str,
    items: list[tuple[ReportContactRow, list[CandidateEvent]]],
    *,
    now: date,
) -> str:
    """`👤 <Имя> — N девушек · 🛫 K улетели (Конв.) · 🟠 X просрочено ·
    💤 Y простаивает · средний цикл Z дн.`"""
    n = len(items)
    flown = 0
    overdue = 0
    idle = 0
    cycle_days: list[int] = []
    for contact, events in items:
        folded = _fold(contact, events, now)
        flew = _has(events, EventType.FLOWN) or _has(
            events, EventType.CONTACT_JOINED_PROGRAM
        )
        if flew:
            flown += 1
            if contact.pipeline_added_at is not None:
                last = max(e.created_at.date() for e in events)
                cycle_days.append((last - contact.pipeline_added_at.date()).days)
        if folded.priority_group == PriorityGroup.IDLE:
            idle += 1
        elif _is_overdue(folded, now):
            overdue += 1
    avg = f"{round(sum(cycle_days) / len(cycle_days))} дн." if cycle_days else "—"
    return (
        f"👤 {name} — {n} девушек · 🛫 {flown} улетели ({_conv(flown, n)}) · "
        f"🟠 {overdue} просрочено · 💤 {idle} простаивает · средний цикл {avg}"
    )


def _is_overdue(folded: CandidateRow, now: date) -> bool:
    """A girl is overdue if any OPEN stage's due date is past `now` (a closed
    stage with a past due is NOT overdue)."""
    _ACTIVE = TrackBStageKind.ACTIVE
    open_dues: list[date | None] = []
    if folded.period.kind == PeriodKind.WAITING:
        open_dues.append(folded.period.expected)
    if folded.analyses.kind == _ACTIVE:
        open_dues.append(folded.analyses.appointment_date)
    if folded.doctor_1st.kind == _ACTIVE:
        open_dues.append(folded.doctor_1st.scheduled_date)
    if folded.doctor_2nd.kind == _ACTIVE:
        open_dues.append(folded.doctor_2nd.scheduled_date)
    if folded.treatment.kind == _ACTIVE:
        open_dues.append(folded.treatment.treatment_end_date)
    if folded.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        open_dues.append(folded.track_c.end_date)
    if folded.track_d.dif_phase == "rescheduled":
        open_dues.append(folded.track_d.dif_date)
    if folded.track_d.flight_phase == "rescheduled":
        open_dues.append(folded.track_d.flight_date)
    return any(d is not None and d < now for d in open_dues)
