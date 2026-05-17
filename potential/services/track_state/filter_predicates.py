"""Track-based filter predicates. Pure functions, no I/O."""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from potential.models.enums import (
    CardMode,
    FilterCategory,
    SubFilterKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.services.track_state.finality import FinalState
from potential.services.track_state.priority import (
    ACTIVE_B,
    is_a_active,
    is_d_active,
    is_d_flight,
)


def _new(
    *,
    is_fresh_cycle: bool = False,
    **_: object,
) -> bool:
    return is_fresh_cycle


def _track_a(*, period: PeriodState, coke: CokeState, **_: object) -> bool:
    return is_a_active(period, coke)


def _track_b(*, track_b: AnalysisTrackState, **_: object) -> bool:
    return track_b.kind in ACTIVE_B


def _track_c(*, track_c: OtherTrackState, **_: object) -> bool:
    return track_c.kind == TrackStateKind.OTHER_ACTIVE


def _track_d(*, track_d: DifTrackState, **_: object) -> bool:
    return is_d_active(track_d)


def _idle(
    *,
    period: PeriodState,
    coke: CokeState,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState,
    track_d: DifTrackState,
    is_fresh_cycle: bool = False,
    **_: object,
) -> bool:
    if _new(is_fresh_cycle=is_fresh_cycle):
        return False
    if is_a_active(period, coke):
        return False
    if track_b.kind in ACTIVE_B:
        return False
    if track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return False
    return not is_d_active(track_d)


_PREDICATES: Final[dict[FilterCategory, Callable[..., bool]]] = {
    FilterCategory.NEW: _new,
    FilterCategory.TRACK_A: _track_a,
    FilterCategory.TRACK_B: _track_b,
    FilterCategory.TRACK_C: _track_c,
    FilterCategory.TRACK_D: _track_d,
    FilterCategory.IDLE: _idle,
}


def matches_filter(
    category: FilterCategory,
    *,
    period: PeriodState,
    coke: CokeState,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState,
    track_d: DifTrackState,
    final: FinalState | None,
    mode: CardMode,
    is_fresh_cycle: bool = False,
) -> bool:
    if mode == CardMode.IN_PROGRAM:
        return False
    return _PREDICATES[category](
        period=period,
        coke=coke,
        track_b=track_b,
        track_c=track_c,
        track_d=track_d,
        final=final,
        mode=mode,
        is_fresh_cycle=is_fresh_cycle,
    )


CATEGORY_SUBS: Final[dict[FilterCategory, tuple[SubFilterKind, ...]]] = {
    FilterCategory.TRACK_A: (SubFilterKind.COKE, SubFilterKind.PERIOD),
    FilterCategory.TRACK_B: (
        SubFilterKind.DOCTOR,
        SubFilterKind.TREATMENT,
        SubFilterKind.ANALYSES,
        SubFilterKind.DONOR,
    ),
    FilterCategory.TRACK_D: (SubFilterKind.FLIGHT, SubFilterKind.DIF),
}


def matches_sub_filter(sub: SubFilterKind, row: CandidateRow) -> bool:
    if sub == SubFilterKind.COKE:
        return row.coke.kind == CokeKind.ACTIVE
    if sub == SubFilterKind.PERIOD:
        return row.period.kind == PeriodKind.WAITING
    if sub == SubFilterKind.DOCTOR:
        b = row.track_b
        if b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
            return True
        return (
            b.kind == TrackStateKind.ANALYSIS_ACTIVE
            and b.substage == "doctor_1st_waiting"
        )
    if sub == SubFilterKind.TREATMENT:
        return row.track_b.kind == TrackStateKind.TREATMENT_ACTIVE
    if sub == SubFilterKind.ANALYSES:
        b = row.track_b
        return (
            b.kind == TrackStateKind.ANALYSIS_ACTIVE
            and b.substage != "doctor_1st_waiting"
        )
    if sub == SubFilterKind.FLIGHT:
        return is_d_flight(row.track_d)
    if sub == SubFilterKind.DIF:
        return is_d_active(row.track_d) and not is_d_flight(row.track_d)
    if sub == SubFilterKind.DONOR:
        return row.track_b.substage in ("donor_2nd_waiting", "doctor_2nd")
    return False


def compute_sub_counts(
    rows: list[CandidateRow],
    category: FilterCategory,
) -> dict[SubFilterKind, int]:
    subs = CATEGORY_SUBS.get(category)
    if not subs:
        return {}
    return {sub: sum(1 for r in rows if matches_sub_filter(sub, r)) for sub in subs}
