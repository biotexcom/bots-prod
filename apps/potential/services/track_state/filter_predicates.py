"""Track-based filter predicates. Pure functions, no I/O."""

from __future__ import annotations

from typing import Final

from apps.potential.models.enums import (
    CardMode,
    FilterCategory,
    PriorityGroup,
    SubFilterKind,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.services.track_state.priority import is_d_active, is_d_flight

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
        SubFilterKind.DONOR,
        SubFilterKind.DOCTOR,
        SubFilterKind.TREATMENT,
        SubFilterKind.ANALYSES,
    ),
    FilterCategory.TRACK_D: (SubFilterKind.FLIGHT, SubFilterKind.DIF),
}


# Each track-B row matches EXACTLY one B sub-filter — the one of its winning
# stage (design §4.2 п.6). This intentionally changes sub-filter counts vs the
# old monolith (a co-active doctor/treatment row no longer double-counts).
_B_GROUP_TO_SUB: Final[dict[PriorityGroup, SubFilterKind]] = {
    PriorityGroup.DOCTOR_2ND: SubFilterKind.DONOR,
    PriorityGroup.DOCTOR_1ST: SubFilterKind.DOCTOR,
    PriorityGroup.TREATMENT: SubFilterKind.TREATMENT,
    PriorityGroup.ANALYSES: SubFilterKind.ANALYSES,
}

_B_SUBS: Final[frozenset[SubFilterKind]] = frozenset(
    {
        SubFilterKind.DONOR,
        SubFilterKind.DOCTOR,
        SubFilterKind.TREATMENT,
        SubFilterKind.ANALYSES,
    }
)


def matches_sub_filter(sub: SubFilterKind, row: CandidateRow) -> bool:
    if sub == SubFilterKind.COKE:
        return row.coke.kind == CokeKind.ACTIVE
    if sub == SubFilterKind.PERIOD:
        return (
            row.period.kind == PeriodKind.WAITING and row.coke.kind != CokeKind.ACTIVE
        )
    if sub == SubFilterKind.FLIGHT:
        return is_d_flight(row.track_d)
    if sub == SubFilterKind.DIF:
        return is_d_active(row.track_d) and not is_d_flight(row.track_d)
    if sub in _B_SUBS:
        return _B_GROUP_TO_SUB.get(row.priority_group) == sub
    return False


def compute_sub_counts(
    rows: list[CandidateRow],
    category: FilterCategory,
) -> dict[SubFilterKind, int]:
    subs = CATEGORY_SUBS.get(category)
    if not subs:
        return {}
    return {sub: sum(1 for r in rows if matches_sub_filter(sub, r)) for sub in subs}
