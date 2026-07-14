"""Per-girl detailed chain rows for the .xlsx.

Walks `candidate_events` chronologically into one structured row per action, with
`↳` sub-rows for reschedules/extensions and exit rows last (docs/system/apps/qa/
report.md §«Report shape — column → event source»). The girl-level flags (💤 idle)
come from the folded `CandidateRow` (reuse, never re-derive — the fold is the
single source). Per-row closed status is a local per-event literal mapping
(🟢/❌/🔴); the live open status (🟡/🟠) is computed inline from the fold's due
dates (`_apply_open_status`). Icons are VERBATIM from `ActionIcon` so the file
matches the screens 1:1.

Known scope (MCP1): a stage shows ONE block (the current cycle); the live
status + close sit on the block's LAST row, earlier reschedule rows keep their
date with `Status = —` (docs/system/apps/qa/report.md
§«Report shape — column → event source»). The COC `Day` + start come from the
folded `CokeState` so they match the card exactly.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any, ClassVar

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import CardMode, EventType, PriorityGroup
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.report import ReportContactRow
from apps.potential.models.track_state import CokeState
from apps.potential.services.report import event_query as eq
from apps.potential.services.report.contact_fold import fold_report_contact
from apps.potential.services.report.display_tokens import (
    DASH,
    action_label,
    entry_token,
    exit_archive,
    exit_reassigned,
    exit_to_calling,
    program_token,
    reentry_tag,
    source_token,
    subrow_came,
    subrow_extension,
    subrow_lab_message,
    subrow_reschedule,
)
from apps.potential.services.report.enums import StatusGlyph
from libs.core.i18n import _t, current_lang

# COC denominator base (21 days per course; +21 per extension).
_COKE_BASE_DAYS = 21

# Handler aliases: every _ChainBuilder handler is (self, event, payload, created).
type _Ev = CandidateEvent
type _P = dict[str, Any]
type _Handler = Callable[["_ChainBuilder", CandidateEvent, dict[str, Any], date], None]


@dataclass(frozen=True, slots=True, kw_only=True)
class RowOut:
    name: str
    source: str
    entry: str
    added: str
    program: str
    action: str
    created: str
    start: str
    day: str
    due: str
    moved: str
    closed: str
    status: str
    full_text: str


@dataclass(slots=True)
class _Line:
    action: str
    created: str = DASH
    start: str = DASH
    day: str = DASH
    due: str = DASH
    moved: str = DASH
    closed: str = DASH
    status: str = DASH
    full_text: str = DASH


@dataclass(slots=True)
class _Block:
    icon: ActionIcon
    lines: list[_Line] = field(default_factory=list)


def _fmt(d: date | None) -> str:
    return f"{d:%d.%m}" if d is not None else DASH


def _full(payload: dict[str, Any], *, donor: bool = False) -> str:
    """The girl's note, in the report's language: prefer the UZ stored text for
    an Uzbek report, the RU text for a Russian report; fall back to the other if
    one side is empty (the normalizer usually stores both). Donor-reject text
    lives in `donor_full_*` (FIX #6)."""
    uz = current_lang() == "uz"
    if donor:
        primary = "donor_full_uz" if uz else "donor_full_ru"
        secondary = "donor_full_ru" if uz else "donor_full_uz"
        text = (
            payload.get(primary)
            or payload.get(secondary)
            or payload.get("full_uz" if uz else "full_ru")
            or payload.get("full_ru" if uz else "full_uz")
        )
    else:
        primary = "full_uz" if uz else "full_ru"
        secondary = "full_ru" if uz else "full_uz"
        text = payload.get(primary) or payload.get(secondary)
    return str(text) if text else DASH


class _ChainBuilder:
    """The chronological event walk → stage blocks. ONE small handler per
    event type (and per ACTION_SCHEDULED kind / completed-cancelled
    reason_code), wired through the registries at the bottom of the class —
    a NEW event type is a new method + one registry line, never another
    branch in a mega-function (owner-approved Post-work refactor of the
    former radon-F build_detail_rows body; behaviour byte-identical)."""

    def __init__(self) -> None:
        self.blocks: list[_Block] = []
        self.open_block: dict[ActionIcon, _Block] = {}
        self.event_stage: dict[int, ActionIcon] = {}
        self.exits: list[_Line] = []
        self._seen_doctor_1st = False

    # ── primitives ──────────────────────────────────────────────────────
    def _open(self, icon: ActionIcon, line: _Line, eid: int) -> None:
        block = _Block(icon=icon, lines=[line])
        self.blocks.append(block)
        self.open_block[icon] = block
        self.event_stage[eid] = icon

    def _close(
        self, icon: ActionIcon, *, closed: date | None, status: str, full: str = DASH
    ) -> None:
        block = self.open_block.get(icon)
        if block is None:
            return
        live = block.lines[-1]
        live.closed = _fmt(closed)
        live.status = status
        if full != DASH:
            live.full_text = full

    def _sub(
        self,
        icon: ActionIcon,
        label: str,
        *,
        created: date | None,
        due: date | None,
        full: str,
        eid: int,
    ) -> None:
        block = self.open_block.get(icon)
        if block is None:
            return
        block.lines.append(
            _Line(
                action=label,
                created=_fmt(created),
                due=_fmt(due),
                full_text=full,
            )
        )
        block.lines[0].moved = f"{len(block.lines) - 1}×"
        self.event_stage[eid] = icon

    def _exit(self, created: date, action: str, full_text: str) -> None:
        self.exits.append(
            _Line(
                action=action,
                created=_fmt(created),
                closed=_fmt(created),
                status=StatusGlyph.OK,
                full_text=full_text,
            )
        )

    # ── dispatch ────────────────────────────────────────────────────────
    def feed(self, ev: CandidateEvent) -> None:
        handler = self._HANDLERS.get(ev.event_type)
        if handler is not None:
            handler(self, ev, ev.payload, ev.created_at.date())

    def _on_scheduled(self, ev: _Ev, p: _P, created: date) -> None:
        handler = self._SCHEDULED_KINDS.get(str(p.get("kind")))
        if handler is not None:
            handler(self, ev, p, created)

    def _on_completed(self, ev: _Ev, p: _P, created: date) -> None:
        handler = self._COMPLETED_REASONS.get(str(p.get("reason_code")))
        if handler is not None:
            handler(self, ev, p, created)

    def _on_cancelled(self, ev: _Ev, p: _P, created: date) -> None:
        handler = self._CANCELLED_REASONS.get(str(p.get("reason_code")))
        if handler is not None:
            handler(self, ev, p, created)

    # ── ACTION_SCHEDULED kinds ──────────────────────────────────────────
    def _sched_period(self, ev: _Ev, p: _P, created: date) -> None:
        self._open(
            ActionIcon.PERIOD,
            _Line(
                action=action_label(ActionIcon.PERIOD),
                created=_fmt(created),
                due=_fmt(eq.parse_date(p.get("expected_date"))),
            ),
            ev.id,
        )

    def _sched_coke(self, ev: _Ev, p: _P, created: date) -> None:
        self._open(
            ActionIcon.COKE,
            _Line(action=action_label(ActionIcon.COKE), created=_fmt(created)),
            ev.id,
        )

    def _sched_analysis(self, ev: _Ev, p: _P, created: date) -> None:
        self._open(
            ActionIcon.ANALYSES,
            _Line(
                action=action_label(
                    ActionIcon.ANALYSES, repeat=bool(p.get("is_retake"))
                ),
                created=_fmt(created),
                due=_fmt(eq.parse_date(p.get("appointment_date"))),
            ),
            ev.id,
        )

    def _sched_doctor_1st(self, ev: _Ev, p: _P, created: date) -> None:
        self._open(
            ActionIcon.DOCTOR_1ST,
            _Line(
                action=action_label(
                    ActionIcon.DOCTOR_1ST, repeat=self._seen_doctor_1st
                ),
                created=_fmt(created),
                due=_fmt(eq.parse_date(p.get("scheduled_date"))),
            ),
            ev.id,
        )
        self._seen_doctor_1st = True

    def _sched_treatment(self, ev: _Ev, p: _P, created: date) -> None:
        supplement = (
            ActionIcon.TREATMENT in self.open_block
            and self.open_block[ActionIcon.TREATMENT].lines[-1].status == DASH
        )
        self._open(
            ActionIcon.TREATMENT,
            _Line(
                action=action_label(ActionIcon.TREATMENT, supplement=supplement),
                created=_fmt(created),
                due=_fmt(eq.parse_date(p.get("end_date"))),
                full_text=_full(p),
            ),
            ev.id,
        )

    def _sched_doctor_2nd(self, ev: _Ev, p: _P, created: date) -> None:
        self._open(
            ActionIcon.DOCTOR_2ND,
            _Line(
                action=action_label(ActionIcon.DOCTOR_2ND),
                created=_fmt(created),
                due=_fmt(eq.parse_date(p.get("scheduled_date"))),
            ),
            ev.id,
        )

    def _on_sent_to_doctor(self, ev: _Ev, p: _P, created: date) -> None:
        # ф4: a conveyor dispatch OPENS the doctor block (mirrors _sched_doctor_*);
        # dispatched = due now (no scheduled date exists on the conveyor path).
        is_first = p.get("duty") == "surrogate_verdict"
        icon = ActionIcon.DOCTOR_1ST if is_first else ActionIcon.DOCTOR_2ND
        if is_first:
            label = action_label(icon, repeat=self._seen_doctor_1st)
            self._seen_doctor_1st = True
        else:
            label = action_label(icon)  # _sched_doctor_2nd tracks no repeat flag
        self._open(
            icon,
            _Line(action=label, created=_fmt(created), due=_fmt(created)),
            ev.id,
        )

    def _sched_other(self, ev: _Ev, p: _P, created: date) -> None:
        self._open(
            ActionIcon.OTHER,
            _Line(
                action=action_label(ActionIcon.OTHER),
                created=_fmt(created),
                due=_fmt(eq.parse_date(p.get("end_date"))),
                full_text=_full(p),
            ),
            ev.id,
        )

    # ── other event types ───────────────────────────────────────────────
    def _on_sent_to_lab(self, ev: _Ev, p: _P, created: date) -> None:
        # 1c §4.6 (plan C18): a brain lab-dispatch opens the ANALYSES block
        # exactly like ACTION_SCHEDULED(kind=analysis).
        self._sched_analysis(ev, p, created)

    # ── 1d receive events (§D-4.4) ──────────────────────────────────────
    def _on_lab_came(self, ev: _Ev, p: _P, created: date) -> None:
        self._sub(
            ActionIcon.ANALYSES,
            subrow_came(),
            created=created,
            due=eq.parse_date(p.get("came_on")),
            full=DASH,
            eid=ev.id,
        )

    def _on_lab_no_show(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.ANALYSES,
            closed=eq.parse_date(p.get("on_date")) or created,
            status=StatusGlyph.FAIL,
        )

    def _on_analyses_collected(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.ANALYSES,
            closed=eq.parse_date(p.get("collected_on")) or created,
            status=StatusGlyph.OK,
        )

    def _on_lab_message(self, ev: _Ev, p: _P, created: date) -> None:
        text = str(p.get("text_ru") or p.get("text_uz") or "")
        self._sub(
            ActionIcon.ANALYSES,
            subrow_lab_message(),
            created=created,
            due=None,
            full=text or DASH,
            eid=ev.id,
        )

    def _on_extended(self, ev: _Ev, p: _P, created: date) -> None:
        icon = self.event_stage.get(int(p.get("previous_event_id", 0)))
        if icon is None:
            return
        label = (
            subrow_extension() if icon is ActionIcon.TREATMENT else subrow_reschedule()
        )
        self._sub(
            icon,
            label,
            created=created,
            due=eq.resolve_date(p),
            full=_full(p),
            eid=ev.id,
        )

    def _on_coke_extended(self, ev: _Ev, p: _P, created: date) -> None:
        self._sub(
            ActionIcon.COKE,
            subrow_extension(),
            created=created,
            due=None,
            full=_full(p),
            eid=ev.id,
        )

    def _sub_or_open_dated(
        self, icon: ActionIcon, ev: _Ev, p: _P, created: date
    ) -> None:
        """DIF/FLIGHT reschedule: a sub-row when the block is open, else a
        fresh block (the first reschedule may arrive before any open block)."""
        due = eq.parse_date(p.get("new_date"))
        if icon in self.open_block:
            self._sub(
                icon,
                subrow_reschedule(),
                created=created,
                due=due,
                full=_full(p),
                eid=ev.id,
            )
        else:
            self._open(
                icon,
                _Line(
                    action=action_label(icon),
                    created=_fmt(created),
                    due=_fmt(due),
                    full_text=_full(p),
                ),
                ev.id,
            )

    def _on_dif_rescheduled(self, ev: _Ev, p: _P, created: date) -> None:
        self._sub_or_open_dated(ActionIcon.DIF, ev, p, created)

    def _on_flight_rescheduled(self, ev: _Ev, p: _P, created: date) -> None:
        self._sub_or_open_dated(ActionIcon.FLIGHT, ev, p, created)

    # ── ACTION_COMPLETED reasons ────────────────────────────────────────
    def _done_period(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.PERIOD,
            status=StatusGlyph.OK,
            closed=eq.parse_date(p.get("period_date")) or created,
        )

    def _done_coke(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.COKE,
            closed=eq.parse_date(p.get("end_date")) or created,
            status=StatusGlyph.OK,
        )

    def _done_other(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.OTHER,
            closed=eq.parse_date(p.get("completion_date")) or created,
            status=StatusGlyph.OK,
        )

    # ── ACTION_CANCELLED reasons ────────────────────────────────────────
    def _cancel_period(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.PERIOD,
            status=StatusGlyph.FAIL,
            full=_full(p),
            closed=eq.parse_date(p.get("cancel_date")) or created,
        )

    def _cancel_coke(self, ev: _Ev, p: _P, created: date) -> None:
        auto = p.get("auto_trigger")
        self._close(
            ActionIcon.COKE,
            closed=eq.parse_date(p.get("stop_date")) or created,
            status=StatusGlyph.OK if auto else StatusGlyph.FAIL,
            full=DASH if auto else _full(p),
        )

    def _cancel_no_show(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.ANALYSES,
            closed=eq.parse_date(p.get("cancel_date")) or created,
            status=StatusGlyph.FAIL,
            full=_full(p),
        )

    def _cancel_not_treated(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.TREATMENT,
            closed=created,
            status=StatusGlyph.FAIL,
            full=_full(p),
        )

    def _cancel_treatment_done(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.TREATMENT,
            closed=eq.parse_date(p.get("completion_date")) or created,
            status=StatusGlyph.OK,
        )

    def _cancel_other(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.OTHER,
            closed=eq.parse_date(p.get("cancel_date")) or created,
            status=StatusGlyph.FAIL,
            full=_full(p),
        )

    # ── verdict / DIF / flight closes ───────────────────────────────────
    def _on_analysis_submitted(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.ANALYSES,
            closed=eq.parse_date(p.get("submitted_at")) or created,
            status=StatusGlyph.OK,
        )

    def _on_analysis_result(self, ev: _Ev, p: _P, created: date) -> None:
        if p.get("verdict") == "rejected":
            self._close(
                ActionIcon.DOCTOR_1ST,
                closed=eq.parse_date(p.get("rejection_date")) or created,
                status=StatusGlyph.REJECT,
                full=_full(p),
            )
        else:
            self._close(
                ActionIcon.DOCTOR_1ST,
                closed=eq.parse_date(p.get("verdict_date")) or created,
                status=StatusGlyph.OK,
            )

    def _on_doctor_verdict(self, ev: _Ev, p: _P, created: date) -> None:
        # ф5 §4.9: the conveyor verdict closes the doctor block opened by the
        # dispatch (mirrors _on_analysis_result); motivation = the reject text.
        icon = (
            ActionIcon.DOCTOR_1ST
            if p.get("duty") == "surrogate_verdict"
            else ActionIcon.DOCTOR_2ND
        )
        if p.get("kind") == "rejected":
            self._close(
                icon,
                closed=created,
                status=StatusGlyph.REJECT,
                full=str(p.get("motivation", "") or DASH),
            )
        else:
            self._close(icon, closed=created, status=StatusGlyph.OK)

    def _on_donor_result(self, ev: _Ev, p: _P, created: date) -> None:
        if p.get("verdict") == "rejected":
            self._close(
                ActionIcon.DOCTOR_2ND,
                closed=created,
                status=StatusGlyph.REJECT,
                full=_full(p, donor=True),
            )
        else:
            self._close(
                ActionIcon.DOCTOR_2ND,
                closed=eq.parse_date(p.get("donor_expected_at")) or created,
                status=StatusGlyph.OK,
            )

    def _on_dif_injected(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.DIF,
            closed=eq.parse_date(p.get("date")) or created,
            status=StatusGlyph.OK,
        )

    def _on_dif_skipped(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.DIF,
            closed=eq.parse_date(p.get("skip_date")) or created,
            status=StatusGlyph.FAIL,
            full=_full(p),
        )

    def _on_flown(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(ActionIcon.FLIGHT, closed=created, status=StatusGlyph.OK)

    def _on_not_flown(self, ev: _Ev, p: _P, created: date) -> None:
        self._close(
            ActionIcon.FLIGHT,
            closed=eq.parse_date(p.get("not_flown_date")) or created,
            status=StatusGlyph.FAIL,
            full=_full(p),
        )

    # ── exit rows ───────────────────────────────────────────────────────
    def _on_archived(self, ev: _Ev, p: _P, created: date) -> None:
        self._exit(created, exit_archive(), _archive_text(p))

    def _on_returned(self, ev: _Ev, p: _P, created: date) -> None:
        self._exit(created, exit_to_calling(), _full(p))

    def _on_reassigned(self, ev: _Ev, p: _P, created: date) -> None:
        target = p.get("to_manager_name", "")
        self._exit(created, exit_reassigned(), f"→ {target}" if target else DASH)

    # ── registries (a new event = one method + one line HERE) ──────────
    _HANDLERS: ClassVar[dict[EventType, _Handler]] = {
        EventType.ACTION_SCHEDULED: _on_scheduled,
        EventType.SENT_TO_LAB: _on_sent_to_lab,
        EventType.LAB_CAME: _on_lab_came,
        EventType.LAB_NO_SHOW: _on_lab_no_show,
        EventType.ANALYSES_COLLECTED: _on_analyses_collected,
        EventType.LAB_MESSAGE: _on_lab_message,
        EventType.ACTION_EXTENDED: _on_extended,
        EventType.COKE_EXTENDED: _on_coke_extended,
        EventType.DIF_RESCHEDULED: _on_dif_rescheduled,
        EventType.FLIGHT_RESCHEDULED: _on_flight_rescheduled,
        EventType.ACTION_COMPLETED: _on_completed,
        EventType.ACTION_CANCELLED: _on_cancelled,
        EventType.ANALYSIS_SUBMITTED: _on_analysis_submitted,
        EventType.ANALYSIS_RESULT: _on_analysis_result,
        EventType.ANALYSIS_DONOR_RESULT: _on_donor_result,
        EventType.SENT_TO_DOCTOR: _on_sent_to_doctor,
        EventType.DOCTOR_VERDICT: _on_doctor_verdict,
        EventType.DIF_INJECTED: _on_dif_injected,
        EventType.DIF_SKIPPED: _on_dif_skipped,
        EventType.FLOWN: _on_flown,
        EventType.NOT_FLOWN: _on_not_flown,
        EventType.CONTACT_ARCHIVED: _on_archived,
        EventType.CONTACT_RETURNED_TO_QUEUE: _on_returned,
        EventType.CONTACT_REASSIGNED: _on_reassigned,
    }
    _SCHEDULED_KINDS: ClassVar[dict[str, _Handler]] = {
        "period_waiting": _sched_period,
        "coke_course": _sched_coke,
        "analysis": _sched_analysis,
        "doctor_1st": _sched_doctor_1st,
        "treatment": _sched_treatment,
        "doctor_2nd": _sched_doctor_2nd,
        "other": _sched_other,
    }
    _COMPLETED_REASONS: ClassVar[dict[str, _Handler]] = {
        "period_started": _done_period,
        "coke_course_finished": _done_coke,
        "done": _done_other,
    }
    _CANCELLED_REASONS: ClassVar[dict[str, _Handler]] = {
        "period_cancelled": _cancel_period,
        "stopped_coke": _cancel_coke,
        "no_show": _cancel_no_show,
        "not_treated": _cancel_not_treated,
        "treatment_completed": _cancel_treatment_done,
        "other_cancelled": _cancel_other,
    }


def build_detail_rows(
    contact: ReportContactRow,
    events: list[CandidateEvent],
    *,
    now: date,
    folded: CandidateRow | None = None,
) -> list[RowOut]:
    folded = folded if folded is not None else fold_report_contact(contact, events, now)
    builder = _ChainBuilder()
    for ev in events:
        builder.feed(ev)
    _apply_coke_state(folded, builder.open_block)
    _apply_open_status(folded, builder.open_block, now)
    return _flatten(contact, events, folded, builder.blocks, builder.exits)


def _archive_text(payload: dict[str, Any]) -> str:
    text = _full(payload)
    if text != DASH:
        return text
    crit = payload.get("criteria_matched")
    return str(crit) if crit else DASH


def _apply_coke_state(
    folded: CandidateRow, open_block: dict[ActionIcon, _Block]
) -> None:
    block = open_block.get(ActionIcon.COKE)
    coke = folded.coke
    if block is None or coke.coke_start is None:
        return
    main = block.lines[0]
    main.start = _fmt(coke.coke_start)
    total = _COKE_BASE_DAYS * (1 + coke.extension_count)
    taken = coke.coke_total_days or coke.coke_day
    main.day = f"{taken}/{total}"


def _apply_open_status(
    folded: CandidateRow, open_block: dict[ActionIcon, _Block], now: date
) -> None:
    """For each stage still OPEN at window end, put the live 🟡/🟠 on its last
    row (read from the folded state's due so it matches the card exactly)."""
    dues: dict[ActionIcon, date | None] = {
        ActionIcon.PERIOD: folded.period.expected,
        ActionIcon.ANALYSES: folded.analyses.appointment_date,
        ActionIcon.DOCTOR_1ST: folded.doctor_1st.scheduled_date,
        ActionIcon.DOCTOR_2ND: folded.doctor_2nd.scheduled_date,
        ActionIcon.TREATMENT: folded.treatment.treatment_end_date,
        ActionIcon.OTHER: folded.track_c.end_date,
        ActionIcon.DIF: folded.track_d.dif_date,
        ActionIcon.FLIGHT: folded.track_d.flight_date,
    }
    for icon, block in open_block.items():
        live = block.lines[-1]
        if live.status != DASH:
            continue  # already closed
        if icon is ActionIcon.COKE:
            live.status = _coke_open_status(folded.coke)
            continue
        due = dues.get(icon)
        if due is None or due >= now:
            live.status = StatusGlyph.DUE_OK
        else:
            days = (now - due).days
            live.status = f"{StatusGlyph.OVERDUE} {days} {_t(ru='д', uz='kun')}"


def _coke_open_status(coke: CokeState) -> str:
    if coke.coke_start is None:
        return StatusGlyph.DUE_OK
    total = _COKE_BASE_DAYS * (1 + coke.extension_count)
    return StatusGlyph.OVERDUE if coke.coke_day > total else StatusGlyph.DUE_OK


def _has_actions(events: list[CandidateEvent]) -> bool:
    return any(ev.event_type != EventType.ADDED_TO_PIPELINE for ev in events)


def _flatten(
    contact: ReportContactRow,
    events: list[CandidateEvent],
    folded: CandidateRow,
    blocks: list[_Block],
    exits: list[_Line],
) -> list[RowOut]:
    # Live status sits on the last row of each block; earlier rows keep their
    # date with Status = — (docs/system/apps/qa/report.md
    # §«Report shape — column → event source»).
    lines: list[_Line] = []
    for block in blocks:
        for i, line in enumerate(block.lines):
            if i < len(block.lines) - 1:
                line.status = DASH
            lines.append(line)
    lines.extend(exits)

    disp = eq.disposition(events)
    # 💤 idle: a flag right on the name (owner decision 2026-06-15) — but ONLY for
    # a girl still IN the pipeline. A girl who left (↩/🗑/🔄 exit row) or joined the
    # program / was rejected also folds to "no open step", yet she is gone, not
    # waiting — no 💤 for her.
    base_name = contact.name or DASH
    exited = bool(exits) or folded.card_mode in (CardMode.IN_PROGRAM, CardMode.REJECTED)
    idle = folded.priority_group == PriorityGroup.IDLE and not exited
    name = f"💤 {base_name}" if idle else base_name
    entry = entry_token(disp if _has_actions(events) else None)
    if _is_reentry(events):
        entry = f"{entry} ({reentry_tag()})"
    source = source_token(contact.source, manually_added=disp == "manually_added")
    added = _fmt(
        contact.pipeline_added_at.date() if contact.pipeline_added_at else None
    )
    program = program_token(contact.program_type)

    out: list[RowOut] = []
    if not lines:
        # entry-only girl (🆕 No actions): a single header row.
        out.append(
            RowOut(
                name=name,
                source=source,
                entry=entry,
                added=added,
                program=program,
                action=entry_token(None),
                created=DASH,
                start=DASH,
                day=DASH,
                due=DASH,
                moved=DASH,
                closed=DASH,
                status="🆕",
                full_text=DASH,
            )
        )
        return out

    for idx, line in enumerate(lines):
        first = idx == 0
        out.append(
            RowOut(
                name=name if first else "",
                source=source if first else "",
                entry=entry if first else "",
                added=added if first else "",
                program=program if first else "",
                action=line.action,
                created=line.created,
                start=line.start,
                day=line.day,
                due=line.due,
                moved=line.moved,
                closed=line.closed,
                status=line.status,
                full_text=line.full_text,
            )
        )
    return out


def _is_reentry(events: list[CandidateEvent]) -> bool:
    for ev in events:
        if ev.event_type == EventType.ADDED_TO_PIPELINE and (
            ev.payload.get("previous_queue_return_event_id")
        ):
            return True
    return False


def _blank(value: str) -> str:
    # An empty cell shows nothing — not a «—» filler (owner decision 2026-06-15).
    return "" if value == DASH else value


def rows_to_cells(rows: list[RowOut]) -> list[list[object]]:
    return [
        [
            _blank(r.name),
            _blank(r.source),
            _blank(r.entry),
            _blank(r.added),
            _blank(r.program),
            _blank(r.action),
            _blank(r.created),
            _blank(r.start),
            _blank(r.day),
            _blank(r.due),
            _blank(r.moved),
            _blank(r.closed),
            _blank(r.status),
            _blank(r.full_text),
        ]
        for r in rows
    ]
