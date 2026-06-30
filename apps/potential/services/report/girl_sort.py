"""Order girls within a manager's detailed sheet (owner decision 2026-06-15):

    ✈️🟢 flown (joined the program) — TOP
    → active AND 💤 idle, by the FURTHEST stage reached this cycle (overdue first
      within a stage; an idle girl has no open due, so she sinks to the bottom of
      her own stage — she is NOT a separate tier below fresh)
    → 🆕 fresh (entry only)
    → ↩️ returned to calling
    → 🗑 archived / doctor-1 reject — bottom

Ranks an active girl by her furthest stage even when that step is already closed
(closing a step is progress, not a demotion). Reuses the fold — never re-derives."""

from __future__ import annotations

from datetime import date
from enum import Enum, auto

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import (
    CardMode,
    EventType,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.report import ReportContactRow
from apps.potential.services.report import event_query as eq
from apps.potential.services.report.contact_fold import fold_report_contact
from apps.potential.services.report.enums import FunnelColumn

type _Item = tuple[ReportContactRow, list[CandidateEvent]]

# Tiers — lower sorts higher in the sheet. Active AND idle girls share the
# STAGED tier (ranked by furthest stage); idle just falls to the bottom of its
# own stage (owner decision 2026-06-15).
_FLOWN, _STAGED, _FRESH, _RETURNED, _ARCHIVED = range(5)
_NO_OPEN = 10**6  # an idle girl has no open due → sorts last inside her stage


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


# rank (from _furthest_stage_rank) → the funnel column for the `now` snapshot.
# Ranks 0..8 are the open stages; rank 9 (nothing reached) is impossible here
# because a non-NEW / non-IDLE girl always has a visible stage. The mapping is
# the explicit form of the rank comments above; drift-locked in test_girl_sort.
_RANK_TO_FUNNEL: dict[int, FunnelColumn] = {
    0: FunnelColumn.FLIGHT_RESCHED,  # ✈️
    1: FunnelColumn.DIF,  # 💉
    2: FunnelColumn.DOCTOR_2,  # 🥼🥼
    3: FunnelColumn.DOCTOR_1,  # 🥼
    4: FunnelColumn.TREATMENT,  # 🤒
    5: FunnelColumn.ANALYSES,  # 🧪
    6: FunnelColumn.COKE,  # 💊
    7: FunnelColumn.PERIOD,  # 🌙
    8: FunnelColumn.BOOKMARK,  # 🔖
}


class NowBucket(Enum):
    """The 💤 idle bucket for the `now` snapshot. Deliberately NOT a FunnelColumn
    member: adding a member would inject a 💤 column into the Excel funnel sheet
    (a regression). The funnel/stage buckets reuse FunnelColumn directly."""

    IDLE = auto()


def now_bucket(item: _Item, folded: CandidateRow) -> FunnelColumn | NowBucket | None:
    """Classify a girl into EXACTLY ONE current-state bucket for the `now`
    snapshot, or None if she has EXITED (flown / returned / archived / rejected)
    — an exited girl is gone, not "currently at" any stage. Strict order:
    exited → None, fresh → 🆕, idle → 💤, else her furthest reached stage
    (open or already closed, per `_furthest_stage_rank`).
    Reuses `_tier` (exit/fresh detection) + `_furthest_stage_rank` — never
    re-derives."""
    contact, events = item
    tier = _tier(contact, events, folded)
    if tier not in (_STAGED, _FRESH):
        return None
    if tier == _FRESH:  # _tier returns _FRESH only for priority_group == NEW
        return FunnelColumn.NEW
    if folded.priority_group == PriorityGroup.IDLE:
        return NowBucket.IDLE
    return _RANK_TO_FUNNEL[_furthest_stage_rank(folded)]


def _open_dues(folded: CandidateRow) -> list[date]:
    """The due date of every OPEN stage (a closed stage is not counted)."""
    dues: list[date | None] = []
    if folded.period.kind == PeriodKind.WAITING:
        dues.append(folded.period.expected)
    if folded.analyses.kind == TrackBStageKind.ACTIVE:
        dues.append(folded.analyses.appointment_date)
    if folded.doctor_1st.kind == TrackBStageKind.ACTIVE:
        dues.append(folded.doctor_1st.scheduled_date)
    if folded.doctor_2nd.kind == TrackBStageKind.ACTIVE:
        dues.append(folded.doctor_2nd.scheduled_date)
    if folded.treatment.kind == TrackBStageKind.ACTIVE:
        dues.append(folded.treatment.treatment_end_date)
    if folded.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        dues.append(folded.track_c.end_date)
    if folded.track_d.dif_phase == "rescheduled":
        dues.append(folded.track_d.dif_date)
    if folded.track_d.flight_phase == "rescheduled":
        dues.append(folded.track_d.flight_date)
    return [d for d in dues if d is not None]


def is_overdue(folded: CandidateRow, now: date) -> bool:
    """A girl is overdue if any OPEN stage's due date is past `now`."""
    return any(d < now for d in _open_dues(folded))


def _tier(
    contact: ReportContactRow, events: list[CandidateEvent], folded: CandidateRow
) -> int:
    if folded.card_mode == CardMode.IN_PROGRAM:
        return _FLOWN  # ✈️🟢 the win
    if (
        contact.status == "archived"
        or folded.card_mode == CardMode.REJECTED
        or eq.has(events, EventType.CONTACT_ARCHIVED)
    ):
        return _ARCHIVED
    if eq.has(events, EventType.CONTACT_RETURNED_TO_QUEUE):
        return _RETURNED
    if folded.priority_group == PriorityGroup.NEW:
        return _FRESH
    return _STAGED  # active OR idle — ranked by furthest stage


def _sort_key(
    item: _Item, now: date, folded_by_id: dict[int, CandidateRow] | None
) -> tuple[int, int, int, int, float]:
    contact, events = item
    folded = (
        folded_by_id[contact.id]
        if folded_by_id is not None
        else fold_report_contact(contact, events, now)
    )
    tier = _tier(contact, events, folded)
    added = contact.pipeline_added_at.timestamp() if contact.pipeline_added_at else 0.0
    if tier == _STAGED:
        # Within one stage: active girls first — ordered exactly like the
        # Потенциальные list, by the nearest open due (most overdue on top, then
        # the soonest date) — then idle girls (no open step) at the bottom.
        dues = _open_dues(folded)
        idle = 0 if dues else 1
        within = min((d - now).days for d in dues) if dues else _NO_OPEN
        return (tier, _furthest_stage_rank(folded), idle, within, -added)
    if tier in (_RETURNED, _ARCHIVED):
        # Exited girls ranked the same way — how far she got before leaving
        # (most advanced on top), newest exit breaking ties.
        return (tier, _furthest_stage_rank(folded), 0, 0, -added)
    # Flown / fresh: newest added on top.
    return (tier, 0, 0, 0, -added)


def sort_report_items(
    items: list[_Item],
    *,
    now: date,
    folded: dict[int, CandidateRow] | None = None,
) -> list[_Item]:
    return sorted(items, key=lambda it: _sort_key(it, now, folded))
