"""Phase S51 — priority-based filter predicates (replaces S18b)."""

from __future__ import annotations

from datetime import datetime

from hypothesis import given, settings
from hypothesis import strategies as st

from potential.models.enums import (
    CardMode,
    FilterCategory,
    PriorityGroup,
)
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.services.track_state.filter_predicates import matches_filter

_TS = datetime(2026, 5, 1)


def _row(
    *,
    priority_group: PriorityGroup = PriorityGroup.IDLE,
    card_mode: CardMode = CardMode.NORMAL,
    is_fresh_cycle: bool = False,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="Test",
        pipeline_added_at=_TS,
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(),
        track_d=DifTrackState(),
        final=None,
        card_mode=card_mode,
        priority_group=priority_group,
        sort_key=(0, 0, 0.0, 1),
        is_fresh_cycle=is_fresh_cycle,
    )


class TestMatchesFilter:
    def test_new_matches_new_group(self) -> None:
        assert matches_filter(
            FilterCategory.NEW, _row(priority_group=PriorityGroup.NEW)
        )

    def test_new_rejects_coke(self) -> None:
        assert not matches_filter(
            FilterCategory.NEW, _row(priority_group=PriorityGroup.COKE)
        )

    def test_track_a_matches_coke(self) -> None:
        assert matches_filter(
            FilterCategory.TRACK_A, _row(priority_group=PriorityGroup.COKE)
        )

    def test_track_a_matches_waiting_period(self) -> None:
        assert matches_filter(
            FilterCategory.TRACK_A, _row(priority_group=PriorityGroup.WAITING_PERIOD)
        )

    def test_track_a_rejects_treatment(self) -> None:
        assert not matches_filter(
            FilterCategory.TRACK_A, _row(priority_group=PriorityGroup.TREATMENT)
        )

    def test_track_b_matches_treatment(self) -> None:
        assert matches_filter(
            FilterCategory.TRACK_B, _row(priority_group=PriorityGroup.TREATMENT)
        )

    def test_track_b_matches_doctor_1st(self) -> None:
        assert matches_filter(
            FilterCategory.TRACK_B, _row(priority_group=PriorityGroup.DOCTOR_1ST)
        )

    def test_track_b_matches_analyses(self) -> None:
        assert matches_filter(
            FilterCategory.TRACK_B, _row(priority_group=PriorityGroup.ANALYSES)
        )

    def test_track_b_matches_doctor_2nd(self) -> None:
        assert matches_filter(
            FilterCategory.TRACK_B, _row(priority_group=PriorityGroup.DOCTOR_2ND)
        )

    def test_track_c_matches_other(self) -> None:
        assert matches_filter(
            FilterCategory.TRACK_C, _row(priority_group=PriorityGroup.OTHER)
        )

    def test_track_d_matches_final(self) -> None:
        assert matches_filter(
            FilterCategory.TRACK_D, _row(priority_group=PriorityGroup.FINAL)
        )

    def test_track_d_matches_dif(self) -> None:
        assert matches_filter(
            FilterCategory.TRACK_D, _row(priority_group=PriorityGroup.DIF)
        )

    def test_idle_matches_idle(self) -> None:
        assert matches_filter(
            FilterCategory.IDLE, _row(priority_group=PriorityGroup.IDLE)
        )

    def test_idle_rejects_coke(self) -> None:
        assert not matches_filter(
            FilterCategory.IDLE, _row(priority_group=PriorityGroup.COKE)
        )

    def test_in_program_never_matches(self) -> None:
        for cat in FilterCategory:
            assert not matches_filter(cat, _row(card_mode=CardMode.IN_PROGRAM))


class TestMultiTrackExclusivity:
    """S51 Bug 2: contact with multiple active tracks appears in ONE filter."""

    def test_coke_plus_treatment_plus_flight_only_track_d(self) -> None:
        row = _row(priority_group=PriorityGroup.FINAL)
        assert matches_filter(FilterCategory.TRACK_D, row)
        assert not matches_filter(FilterCategory.TRACK_A, row)
        assert not matches_filter(FilterCategory.TRACK_B, row)

    def test_coke_plus_treatment_only_track_b(self) -> None:
        row = _row(priority_group=PriorityGroup.TREATMENT)
        assert matches_filter(FilterCategory.TRACK_B, row)
        assert not matches_filter(FilterCategory.TRACK_A, row)

    def test_coke_plus_period_only_track_a_coke(self) -> None:
        row = _row(priority_group=PriorityGroup.COKE)
        assert matches_filter(FilterCategory.TRACK_A, row)


class TestHypothesisPartition:
    @given(pg=st.sampled_from(list(PriorityGroup)))
    @settings(max_examples=50)
    def test_each_priority_matches_exactly_one_filter(self, pg: PriorityGroup) -> None:
        row = _row(priority_group=pg)
        matched = [cat for cat in FilterCategory if matches_filter(cat, row)]
        assert len(matched) == 1, f"PriorityGroup.{pg.name} matched {matched}"

    @given(pg=st.sampled_from(list(PriorityGroup)))
    def test_in_program_matches_nothing(self, pg: PriorityGroup) -> None:
        row = _row(priority_group=pg, card_mode=CardMode.IN_PROGRAM)
        matched = [cat for cat in FilterCategory if matches_filter(cat, row)]
        assert matched == []
