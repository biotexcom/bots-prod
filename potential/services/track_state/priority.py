"""Phase S11 — priority group + hottest-track selection (pure functions).

Pure compute, no I/O, no `_lang_var` dependency. Reads only the pre-computed
track-state dataclasses + `today: date`. Used by `compute_sort_key` and by
the list renderer for icon dispatch.

PM-S11-13: tie-breaker by track order A > B > C (matches `compute_card_mode`).
"""

from __future__ import annotations

from datetime import date
from enum import IntEnum
from typing import Final

from potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


# Tie-breaker among equally-hot tracks. Track A wins, then B, then C.
class _TrackOrder(IntEnum):
    A = 0
    B = 1
    C = 2


_FAR_FUTURE: Final[int] = (
    999  # CLOSED / EMPTY tracks return this from days_to_event_zero
)


def days_to_event_zero(
    state: PeriodTrackState | AnalysisTrackState | OtherTrackState,
    today: date,
) -> int:
    """Per spec §1.6: -overdue for past, 0 for today, +days for future.

    Returns `_FAR_FUTURE` for inactive states (EMPTY / CLOSED_*) so they never
    win the hottest-track competition.
    """
    if isinstance(state, PeriodTrackState):
        if state.kind == TrackStateKind.WAITING_PERIOD and state.expected is not None:
            return (state.expected - today).days
        if state.kind == TrackStateKind.COKE_ACTIVE:
            return 21 - state.coke_day
        return _FAR_FUTURE

    if isinstance(state, AnalysisTrackState):
        if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
            if state.submitted_at is not None and state.days_since_submit > 0:
                return -state.days_since_submit
            if state.overdue_days > 0:
                return -state.overdue_days
            if state.appointment_date is not None:
                return (state.appointment_date - today).days
            return _FAR_FUTURE
        if (
            state.kind == TrackStateKind.TREATMENT_ACTIVE
            and state.treatment_end_date is not None
        ):
            return (state.treatment_end_date - today).days
        return _FAR_FUTURE

    # OtherTrackState
    if state.kind == TrackStateKind.OTHER_ACTIVE and state.end_date is not None:
        return (state.end_date - today).days
    return _FAR_FUTURE


_ACTIVE_A: Final[frozenset[TrackStateKind]] = frozenset(
    {
        TrackStateKind.WAITING_PERIOD,
        TrackStateKind.COKE_ACTIVE,
    }
)
_ACTIVE_B: Final[frozenset[TrackStateKind]] = frozenset(
    {
        TrackStateKind.ANALYSIS_ACTIVE,
        TrackStateKind.TREATMENT_ACTIVE,
    }
)


def pick_hottest_track(row: CandidateRow, today: date) -> _TrackOrder | None:
    """Return the track with smallest `days_to_event_zero` (most overdue / soonest).

    Tie-breaker: A > B > C (spec §1.6 + `compute_card_mode` precedent).
    Returns None if no track is active (caller decides NEW vs IDLE).
    """
    candidates: list[tuple[int, _TrackOrder]] = []
    if row.track_a.kind in _ACTIVE_A:
        candidates.append((days_to_event_zero(row.track_a, today), _TrackOrder.A))
    if row.track_b.kind in _ACTIVE_B:
        candidates.append((days_to_event_zero(row.track_b, today), _TrackOrder.B))
    if row.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        candidates.append((days_to_event_zero(row.track_c, today), _TrackOrder.C))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][1]


def compute_priority_group(row: CandidateRow, today: date) -> PriorityGroup:
    """One group per row per spec §1.6 hierarchy.

    Final modes (REJECTED, NOT_JOINED) short-circuit before track inspection.
    """
    if row.card_mode == CardMode.REJECTED:
        return PriorityGroup.REJECTED
    if row.card_mode == CardMode.NOT_JOINED:
        return PriorityGroup.NOT_JOINED

    all_empty = (
        row.track_a.kind == TrackStateKind.EMPTY
        and row.track_b.kind == TrackStateKind.EMPTY
        and row.track_c.kind == TrackStateKind.EMPTY
    )
    if all_empty:
        return PriorityGroup.NEW

    hottest = pick_hottest_track(row, today)
    if hottest is None:
        return PriorityGroup.IDLE

    if hottest == _TrackOrder.A:
        if row.track_a.kind == TrackStateKind.WAITING_PERIOD:
            return PriorityGroup.WAITING_PERIOD
        return PriorityGroup.COKE
    if hottest == _TrackOrder.B:
        if row.track_b.kind == TrackStateKind.ANALYSIS_ACTIVE:
            return PriorityGroup.ANALYSES
        return PriorityGroup.TREATMENT
    return PriorityGroup.OTHER
