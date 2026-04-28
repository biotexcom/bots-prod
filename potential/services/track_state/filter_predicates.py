"""Pure 5-category filter predicates over already-folded track states (Phase S11).

Per `docs/potential/potential-list-ui.md` §3.1 (post-S11). Reuses
`compute_track_*` results — no event walking, no I/O. Each category is one
function in a `_PREDICATES` dispatch table.

PM-S7-1: every predicate is O(1) — just attribute reads + enum compares.
At PM-S7-1 budget (~100 active contacts × 5 categories = 500 calls/click)
this stays well under 50 ms p95.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Final

from potential.models.enums import CardMode, FilterCategory, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finality import FinalState

# Closed kinds — finished work, NOT active.
_CLOSED_KINDS: Final[frozenset[TrackStateKind]] = frozenset(
    {
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    }
)


def _today_period(a: PeriodTrackState, now: date) -> bool:
    return (a.kind == TrackStateKind.WAITING_PERIOD and a.expected == now) or (
        a.kind == TrackStateKind.COKE_ACTIVE and a.coke_day == 21
    )


def _today_analyses(b: AnalysisTrackState, now: date) -> bool:
    return (b.kind == TrackStateKind.ANALYSIS_ACTIVE and b.appointment_date == now) or (
        b.kind == TrackStateKind.TREATMENT_ACTIVE and b.treatment_end_date == now
    )


def _today_other(c: OtherTrackState, now: date) -> bool:
    return c.kind == TrackStateKind.OTHER_ACTIVE and c.end_date == now


def _today(
    *,
    track_a: PeriodTrackState,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState,
    now: date,
) -> bool:
    return (
        _today_period(track_a, now)
        or _today_analyses(track_b, now)
        or _today_other(track_c, now)
    )


def _overdue(
    *,
    track_a: PeriodTrackState,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState,
) -> bool:
    return (
        track_a.overdue_days > 0 or track_b.overdue_days > 0 or track_c.overdue_days > 0
    )


def _new(
    *,
    track_a: PeriodTrackState,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState,
) -> bool:
    return (
        track_a.kind == TrackStateKind.EMPTY
        and track_b.kind == TrackStateKind.EMPTY
        and track_c.kind == TrackStateKind.EMPTY
    )


def _idle(
    *,
    track_a: PeriodTrackState,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState,
) -> bool:
    """All tracks closed (not active, not all-empty) — hoarding signal.

    NEW (everything empty) is excluded — it has its own filter category.
    IDLE = "the trainee did some work but parked the contact" — at least one
    closed track, no active track. Per `potential-list-ui.md` §"💤 Простаивают".
    """
    if _new(track_a=track_a, track_b=track_b, track_c=track_c):
        return False
    return all(
        t.kind in _CLOSED_KINDS or t.kind == TrackStateKind.EMPTY
        for t in (track_a, track_b, track_c)
    )


def _today_inbox(
    *,
    track_a: PeriodTrackState,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState,
    mode: CardMode,
    now: date,
    **_: object,
) -> bool:
    if mode not in {CardMode.NORMAL, CardMode.OTHER_ACTIVE}:
        return False
    return (
        _new(track_a=track_a, track_b=track_b, track_c=track_c)
        or _overdue(track_a=track_a, track_b=track_b, track_c=track_c)
        or _today(track_a=track_a, track_b=track_b, track_c=track_c, now=now)
    )


def _period(*, track_a: PeriodTrackState, mode: CardMode, **_: object) -> bool:
    return mode == CardMode.NORMAL and track_a.kind in {
        TrackStateKind.WAITING_PERIOD,
        TrackStateKind.COKE_ACTIVE,
    }


def _analyses_or_treatment(
    *,
    track_b: AnalysisTrackState,
    mode: CardMode,
    **_: object,
) -> bool:
    return mode == CardMode.NORMAL and track_b.kind in {
        TrackStateKind.ANALYSIS_ACTIVE,
        TrackStateKind.TREATMENT_ACTIVE,
    }


def _idle_dispatch(
    *,
    track_a: PeriodTrackState,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState,
    mode: CardMode,
    **_: object,
) -> bool:
    return mode == CardMode.NORMAL and _idle(
        track_a=track_a, track_b=track_b, track_c=track_c
    )


def _finals(*, mode: CardMode, **_: object) -> bool:
    return mode in {CardMode.REJECTED, CardMode.NOT_JOINED}


_PREDICATES: Final[dict[FilterCategory, Callable[..., bool]]] = {
    FilterCategory.TODAY_INBOX: _today_inbox,
    FilterCategory.PERIOD: _period,
    FilterCategory.ANALYSES: _analyses_or_treatment,
    FilterCategory.IDLE: _idle_dispatch,
    FilterCategory.FINALS: _finals,
}


def matches_filter(
    category: FilterCategory,
    *,
    track_a: PeriodTrackState,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState,
    final: FinalState | None,
    mode: CardMode,
    now: date,
) -> bool:
    """Pure predicate — no I/O, no logging. PM-S7-1: O(1) per call.

    IN_PROGRAM contacts are excluded from the list entirely (per
    `potential-list-ui.md`), so they never match any filter category.
    """
    if mode == CardMode.IN_PROGRAM:
        return False
    return _PREDICATES[category](
        track_a=track_a,
        track_b=track_b,
        track_c=track_c,
        final=final,
        mode=mode,
        now=now,
    )
