"""Track-based filter predicates. Pure functions, no I/O."""

from __future__ import annotations

from typing import Final

from potential.models.enums import (
    CardMode,
    FilterCategory,
    PriorityGroup,
    SubFilterKind,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind
from potential.services.track_state.priority import is_d_active, is_d_flight

_GROUP_TO_CATEGORY: Final[dict[PriorityGroup, FilterCategory]] = {
    PriorityGroup.FINAL: FilterCategory.TRACK_D,
    PriorityGroup.DIF: FilterCategory.TRACK_D,
    PriorityGroup.TREATMENT: FilterCategory.TRACK_B,
    PriorityGroup.DOCTOR_1ST: FilterCategory.TRACK_B,
    PriorityGroup.DOCTOR_2ND: FilterCategory.TRACK_B,
    PriorityGroup.ANALYSES: FilterCategory.TRACK_B,
    PriorityGroup.COKE: FilterCategory.TRACK_A,
    PriorityGroup.WAITING_PERIOD: FilterCategory.TRACK_A,
    PriorityGroup.OTHER: FilterCategory.TRACK_C,
}


def matches_filter(category: FilterCategory, row: CandidateRow) -> bool:
    if row.card_mode == CardMode.IN_PROGRAM:
        return False
    if category == FilterCategory.NEW:
        return row.priority_group == PriorityGroup.NEW
    if category == FilterCategory.IDLE:
        return row.priority_group == PriorityGroup.IDLE
    return _GROUP_TO_CATEGORY.get(row.priority_group) == category


CATEGORY_SUBS: Final[dict[FilterCategory, tuple[SubFilterKind, ...]]] = {
    FilterCategory.TRACK_A: (SubFilterKind.COKE, SubFilterKind.PERIOD),
    FilterCategory.TRACK_B: (
        SubFilterKind.TREATMENT,
        SubFilterKind.DOCTOR,
        SubFilterKind.ANALYSES,
        SubFilterKind.DONOR,
    ),
    FilterCategory.TRACK_D: (SubFilterKind.FLIGHT, SubFilterKind.DIF),
}


def matches_sub_filter(sub: SubFilterKind, row: CandidateRow) -> bool:
    if sub == SubFilterKind.COKE:
        return row.coke.kind == CokeKind.ACTIVE
    if sub == SubFilterKind.PERIOD:
        return (
            row.period.kind == PeriodKind.WAITING and row.coke.kind != CokeKind.ACTIVE
        )
    if sub == SubFilterKind.DOCTOR:
        b = row.track_b
        if b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
            return True
        if b.kind == TrackStateKind.ANALYSIS_ACTIVE and (
            b.substage == "doctor_1st_waiting"
            or b.doctor_1st_kind == TrackBStageKind.ACTIVE
        ):
            return True
        if b.kind == TrackStateKind.TREATMENT_ACTIVE:
            return b.doctor_1st_kind == TrackBStageKind.ACTIVE
        return False
    if sub == SubFilterKind.TREATMENT:
        b = row.track_b
        if b.kind != TrackStateKind.TREATMENT_ACTIVE:
            return False
        return (
            b.doctor_1st_kind != TrackBStageKind.ACTIVE
            and b.doctor_2nd_kind != TrackBStageKind.ACTIVE
            and b.analyses_kind != TrackBStageKind.ACTIVE
        )
    if sub == SubFilterKind.ANALYSES:
        b = row.track_b
        if b.kind == TrackStateKind.ANALYSIS_ACTIVE:
            return (
                b.substage != "doctor_1st_waiting"
                and b.doctor_1st_kind != TrackBStageKind.ACTIVE
            )
        if b.kind == TrackStateKind.TREATMENT_ACTIVE:
            return b.analyses_kind == TrackBStageKind.ACTIVE
        return False
    if sub == SubFilterKind.FLIGHT:
        return is_d_flight(row.track_d)
    if sub == SubFilterKind.DIF:
        return is_d_active(row.track_d) and not is_d_flight(row.track_d)
    if sub == SubFilterKind.DONOR:
        b = row.track_b
        if b.substage in ("donor_2nd_waiting", "doctor_2nd"):
            return True
        if b.kind == TrackStateKind.TREATMENT_ACTIVE:
            return b.doctor_2nd_kind == TrackBStageKind.ACTIVE
        return False
    return False


def compute_sub_counts(
    rows: list[CandidateRow],
    category: FilterCategory,
) -> dict[SubFilterKind, int]:
    subs = CATEGORY_SUBS.get(category)
    if not subs:
        return {}
    return {sub: sum(1 for r in rows if matches_sub_filter(sub, r)) for sub in subs}
