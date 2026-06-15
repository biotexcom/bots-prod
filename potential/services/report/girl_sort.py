"""Order girls within a manager's detailed sheet (owner decision 2026-06-15):

    ✈️🟢 flown (joined the program) — TOP
    → active, by the FURTHEST stage reached this cycle (overdue first within a stage)
    → 🆕 fresh (entry only)
    → 💤 idle (all closed, nothing open)
    → ↩️ returned to calling
    → 🗑 archived / doctor-1 reject — bottom

Ranks an active girl by her furthest stage even when that step is already closed
(closing a step is progress, not a demotion). Reuses the fold — never re-derives."""

from __future__ import annotations

from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import (
    CardMode,
    EventType,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.report import ReportContactRow
from potential.services.report.contact_fold import fold_report_contact

type _Item = tuple[ReportContactRow, list[CandidateEvent]]

# Tiers — lower sorts higher in the sheet.
_FLOWN, _ACTIVE, _FRESH, _IDLE, _RETURNED, _ARCHIVED = range(6)


def _has(events: list[CandidateEvent], etype: EventType) -> bool:
    return any(e.event_type == etype for e in events)


def _furthest_stage_rank(folded: CandidateRow) -> int:
    """0 = furthest along (flight) … 9 = nothing reached. Detects a stage as
    reached when its state is non-EMPTY (open OR already closed)."""
    if folded.track_d.flight_phase is not None:
        return 0  # ✈️
    if folded.track_d.dif_phase is not None:
        return 1  # 💉
    if folded.doctor_2nd.kind != TrackBStageKind.EMPTY:
        return 2  # 🥼🥼
    if folded.doctor_1st.kind != TrackBStageKind.EMPTY:
        return 3  # 🥼
    if folded.treatment.kind != TrackBStageKind.EMPTY:
        return 4  # 🤒
    if folded.analyses.kind != TrackBStageKind.EMPTY:
        return 5  # 🧪
    if folded.coke.kind != CokeKind.EMPTY:
        return 6  # 💊
    if folded.period.kind != PeriodKind.EMPTY:
        return 7  # 🌙
    if folded.track_c.kind != TrackStateKind.EMPTY:
        return 8  # 🔖
    return 9


def is_overdue(folded: CandidateRow, now: date) -> bool:
    """A girl is overdue if any OPEN stage's due date is past `now` (a closed
    stage with a past due is NOT overdue)."""
    open_dues: list[date | None] = []
    if folded.period.kind == PeriodKind.WAITING:
        open_dues.append(folded.period.expected)
    if folded.analyses.kind == TrackBStageKind.ACTIVE:
        open_dues.append(folded.analyses.appointment_date)
    if folded.doctor_1st.kind == TrackBStageKind.ACTIVE:
        open_dues.append(folded.doctor_1st.scheduled_date)
    if folded.doctor_2nd.kind == TrackBStageKind.ACTIVE:
        open_dues.append(folded.doctor_2nd.scheduled_date)
    if folded.treatment.kind == TrackBStageKind.ACTIVE:
        open_dues.append(folded.treatment.treatment_end_date)
    if folded.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        open_dues.append(folded.track_c.end_date)
    if folded.track_d.dif_phase == "rescheduled":
        open_dues.append(folded.track_d.dif_date)
    if folded.track_d.flight_phase == "rescheduled":
        open_dues.append(folded.track_d.flight_date)
    return any(d is not None and d < now for d in open_dues)


def _tier(
    contact: ReportContactRow, events: list[CandidateEvent], folded: CandidateRow
) -> int:
    if folded.card_mode == CardMode.IN_PROGRAM:
        return _FLOWN  # ✈️🟢 the win
    if (
        contact.status == "archived"
        or folded.card_mode == CardMode.REJECTED
        or _has(events, EventType.CONTACT_ARCHIVED)
    ):
        return _ARCHIVED
    if _has(events, EventType.CONTACT_RETURNED_TO_QUEUE):
        return _RETURNED
    if folded.priority_group == PriorityGroup.NEW:
        return _FRESH
    if folded.priority_group == PriorityGroup.IDLE:
        return _IDLE
    return _ACTIVE


def _sort_key(item: _Item, now: date) -> tuple[int, int, int, float]:
    contact, events = item
    folded = fold_report_contact(contact, events, now)
    tier = _tier(contact, events, folded)
    added = contact.pipeline_added_at.timestamp() if contact.pipeline_added_at else 0.0
    if tier == _ACTIVE:
        # Within a stage: overdue first, then the longest-waiting girl on top.
        overdue = 0 if is_overdue(folded, now) else 1
        return (tier, _furthest_stage_rank(folded), overdue, added)
    # Flown / fresh / idle / exits: newest added on top.
    return (tier, 0, 0, -added)


def sort_report_items(items: list[_Item], *, now: date) -> list[_Item]:
    return sorted(items, key=lambda it: _sort_key(it, now))
