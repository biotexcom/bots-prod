"""S54 — treatment demotion in sub-filter predicates.

Winner-based: the row's `priority_group` IS the already-demoted winning stage
(design §4.2 п.6), so each row matches exactly one B sub-filter.
"""

from __future__ import annotations

from datetime import datetime

from potential.models.enums import (
    CardMode,
    PriorityGroup,
    SubFilterKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.services.track_state.filter_predicates import matches_sub_filter


def _row(*, group: PriorityGroup) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="test",
        pipeline_added_at=datetime(2026, 4, 1),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=group,
        sort_key=(0, 0, 0.0, -1),
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(),  # transitional; field removed in D2
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
    )


class TestTreatmentDemotionSubFilter:
    def test_treatment_with_analyses_excludes_from_treatment_filter(self) -> None:
        # treatment + analyses co-active → winner ANALYSES.
        row = _row(group=PriorityGroup.ANALYSES)
        assert not matches_sub_filter(SubFilterKind.TREATMENT, row)

    def test_treatment_with_analyses_matches_analyses_filter(self) -> None:
        row = _row(group=PriorityGroup.ANALYSES)
        assert matches_sub_filter(SubFilterKind.ANALYSES, row)

    def test_treatment_with_doctor_1st_matches_doctor_filter(self) -> None:
        row = _row(group=PriorityGroup.DOCTOR_1ST)
        assert matches_sub_filter(SubFilterKind.DOCTOR, row)

    def test_treatment_with_doctor_2nd_matches_donor_filter(self) -> None:
        row = _row(group=PriorityGroup.DOCTOR_2ND)
        assert matches_sub_filter(SubFilterKind.DONOR, row)

    def test_pure_treatment_stays_in_treatment_filter(self) -> None:
        row = _row(group=PriorityGroup.TREATMENT)
        assert matches_sub_filter(SubFilterKind.TREATMENT, row)

    def test_treatment_without_active_doctor_excludes_from_doctor_filter(self) -> None:
        # doctor_1st closed → treatment is the winner → not in DOCTOR filter.
        row = _row(group=PriorityGroup.TREATMENT)
        assert not matches_sub_filter(SubFilterKind.DOCTOR, row)
