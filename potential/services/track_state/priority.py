"""List exclusivity, priority group, determining track (pure functions)."""

from __future__ import annotations

from typing import Final

from potential.models.enums import PriorityGroup, TrackBStageKind, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import CokeState, DifTrackState, PeriodState

ACTIVE_B: Final[frozenset[TrackStateKind]] = frozenset(
    {
        TrackStateKind.ANALYSIS_ACTIVE,
        TrackStateKind.TREATMENT_ACTIVE,
        TrackStateKind.WAITING_DONOR_VERDICT,
    }
)


def is_a_active(period: PeriodState, coke: CokeState) -> bool:
    return period.kind == PeriodKind.WAITING or coke.kind == CokeKind.ACTIVE


def is_d_active(td: DifTrackState) -> bool:
    if td.flight_phase == "rescheduled" and td.flight_date is not None:
        return True
    return td.dif_phase == "rescheduled" and td.dif_date is not None


def is_d_flight(td: DifTrackState) -> bool:
    return td.flight_phase == "rescheduled" and td.flight_date is not None


def list_visible_tracks(row: CandidateRow) -> list[str]:
    visible: list[str] = []
    if is_a_active(row.period, row.coke):
        visible.append("A")
    b = row.track_b
    if (
        b.kind in ACTIVE_B
        or b.analyses_kind == TrackBStageKind.ACTIVE
        or b.doctor_1st_kind == TrackBStageKind.ACTIVE
        or b.treatment_kind == TrackBStageKind.ACTIVE
        or b.doctor_2nd_kind == TrackBStageKind.ACTIVE
    ):
        visible.append("B")
    if row.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        visible.append("C")
    if is_d_active(row.track_d):
        visible.append("D")
    return visible


def group_for_track(row: CandidateRow, track_letter: str) -> PriorityGroup:
    if track_letter == "D":
        if is_d_flight(row.track_d):
            return PriorityGroup.FINAL
        return PriorityGroup.DIF
    if track_letter == "A":
        if row.coke.kind == CokeKind.ACTIVE:
            return PriorityGroup.COKE
        if row.period.kind == PeriodKind.WAITING:
            return PriorityGroup.WAITING_PERIOD
        return PriorityGroup.IDLE
    if track_letter == "B":
        if row.track_b.kind == TrackStateKind.ANALYSIS_ACTIVE:
            if (
                row.track_b.substage == "doctor_1st_waiting"
                or row.track_b.doctor_1st_kind == TrackBStageKind.ACTIVE
            ):
                return PriorityGroup.DOCTOR_1ST
            return PriorityGroup.ANALYSES
        if row.track_b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
            return PriorityGroup.DOCTOR_2ND
        b = row.track_b
        if b.doctor_1st_kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.DOCTOR_1ST
        if b.doctor_2nd_kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.DOCTOR_2ND
        if b.analyses_kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.ANALYSES
        if b.treatment_kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.TREATMENT
        return PriorityGroup.IDLE
    mapping: dict[TrackStateKind, PriorityGroup] = {
        TrackStateKind.OTHER_ACTIVE: PriorityGroup.OTHER,
    }
    return mapping.get(row.track_c.kind, PriorityGroup.IDLE)


def compute_priority_group(row: CandidateRow) -> PriorityGroup:
    visible = list_visible_tracks(row)
    if visible:
        groups = [group_for_track(row, t) for t in visible]
        non_treatment = [g for g in groups if g != PriorityGroup.TREATMENT]
        if non_treatment:
            return min(non_treatment)
        return min(groups)
    if row.is_fresh_cycle:
        return PriorityGroup.NEW
    return PriorityGroup.IDLE
