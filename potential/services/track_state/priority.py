"""List exclusivity, priority group, determining track (pure functions)."""

from __future__ import annotations

from typing import Final

from potential.models.enums import PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.track_state import DifTrackState

ACTIVE_A: Final[frozenset[TrackStateKind]] = frozenset(
    {
        TrackStateKind.WAITING_PERIOD,
        TrackStateKind.COKE_ACTIVE,
        TrackStateKind.WAITING_COKE,
    }
)
ACTIVE_B: Final[frozenset[TrackStateKind]] = frozenset(
    {
        TrackStateKind.ANALYSIS_ACTIVE,
        TrackStateKind.TREATMENT_ACTIVE,
        TrackStateKind.WAITING_DONOR_VERDICT,
    }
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
        if row.track_a.kind == TrackStateKind.COKE_ACTIVE and not is_d_flight(
            row.track_d
        ):
            visible.append("A")
        visible.append("D")
        return visible
    visible = []
    if row.track_a.kind in ACTIVE_A:
        visible.append("A")
    if row.track_b.kind in ACTIVE_B:
        visible.append("B")
    return visible


_TRACK_TO_GROUP: Final[dict[str, dict[TrackStateKind, PriorityGroup]]] = {
    "A": {
        TrackStateKind.WAITING_PERIOD: PriorityGroup.WAITING_PERIOD,
        TrackStateKind.COKE_ACTIVE: PriorityGroup.COKE,
        TrackStateKind.WAITING_COKE: PriorityGroup.COKE,
    },
    "B": {
        TrackStateKind.ANALYSIS_ACTIVE: PriorityGroup.ANALYSES,
        TrackStateKind.TREATMENT_ACTIVE: PriorityGroup.TREATMENT,
        TrackStateKind.WAITING_DONOR_VERDICT: PriorityGroup.WAITING_DONOR_VERDICT,
    },
    "C": {
        TrackStateKind.OTHER_ACTIVE: PriorityGroup.OTHER,
    },
}


def group_for_track(row: CandidateRow, track_letter: str) -> PriorityGroup:
    if track_letter == "D":
        if is_d_flight(row.track_d):
            return PriorityGroup.FINAL
        return PriorityGroup.DIF
    if track_letter == "A":
        kind = row.track_a.kind
    elif track_letter == "B":
        kind = row.track_b.kind
    else:
        kind = row.track_c.kind
    return _TRACK_TO_GROUP[track_letter].get(kind, PriorityGroup.IDLE)


def _has_any_events(row: CandidateRow) -> bool:
    if row.track_a.kind != TrackStateKind.EMPTY:
        return True
    if row.track_b.kind != TrackStateKind.EMPTY:
        return True
    if row.track_c.kind != TrackStateKind.EMPTY:
        return True
    td = row.track_d
    return td.dif_phase is not None or td.flight_phase is not None


def compute_priority_group(row: CandidateRow) -> PriorityGroup:
    visible = list_visible_tracks(row)
    if visible:
        groups = [group_for_track(row, t) for t in visible]
        return min(groups)
    if not _has_any_events(row):
        return PriorityGroup.NEW
    return PriorityGroup.IDLE
