"""List exclusivity, priority group, determining track (pure functions)."""

from __future__ import annotations

from typing import Final

from potential.models.enums import PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import DifTrackState, PeriodTrackState

ACTIVE_B: Final[frozenset[TrackStateKind]] = frozenset(
    {
        TrackStateKind.ANALYSIS_ACTIVE,
        TrackStateKind.TREATMENT_ACTIVE,
        TrackStateKind.WAITING_DONOR_VERDICT,
    }
)


def is_a_active(track_a: PeriodTrackState) -> bool:
    return (
        track_a.period_kind == PeriodKind.WAITING
        or track_a.coke_kind == CokeKind.ACTIVE
    )


def is_d_active(td: DifTrackState) -> bool:
    if td.flight_phase == "rescheduled" and td.flight_date is not None:
        return True
    return td.dif_phase == "rescheduled" and td.dif_date is not None


def is_d_flight(td: DifTrackState) -> bool:
    return td.flight_phase == "rescheduled" and td.flight_date is not None


def list_visible_tracks(row: CandidateRow) -> list[str]:
    if row.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return ["C"]
    if is_d_active(row.track_d):
        visible: list[str] = []
        if row.track_a.coke_kind == CokeKind.ACTIVE and not is_d_flight(row.track_d):
            visible.append("A")
        visible.append("D")
        return visible
    visible = []
    if is_a_active(row.track_a):
        visible.append("A")
    if row.track_b.kind in ACTIVE_B:
        visible.append("B")
    return visible


def group_for_track(row: CandidateRow, track_letter: str) -> PriorityGroup:
    if track_letter == "D":
        if is_d_flight(row.track_d):
            return PriorityGroup.FINAL
        return PriorityGroup.DIF
    if track_letter == "A":
        ta = row.track_a
        if ta.coke_kind == CokeKind.ACTIVE:
            return PriorityGroup.COKE
        if ta.period_kind == PeriodKind.WAITING:
            return PriorityGroup.WAITING_PERIOD
        return PriorityGroup.IDLE
    kind = row.track_b.kind if track_letter == "B" else row.track_c.kind
    mapping: dict[TrackStateKind, PriorityGroup] = {
        TrackStateKind.ANALYSIS_ACTIVE: PriorityGroup.ANALYSES,
        TrackStateKind.TREATMENT_ACTIVE: PriorityGroup.TREATMENT,
        TrackStateKind.WAITING_DONOR_VERDICT: PriorityGroup.WAITING_DONOR_VERDICT,
        TrackStateKind.OTHER_ACTIVE: PriorityGroup.OTHER,
    }
    return mapping.get(kind, PriorityGroup.IDLE)


def compute_priority_group(row: CandidateRow) -> PriorityGroup:
    visible = list_visible_tracks(row)
    if visible:
        groups = [group_for_track(row, t) for t in visible]
        return min(groups)
    if row.is_fresh_cycle:
        return PriorityGroup.NEW
    return PriorityGroup.IDLE
