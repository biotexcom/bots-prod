"""S22d §14 — sub-filter predicates per SubFilterKind.

Track-B sub-filter is winner-based: one contact matches EXACTLY one B sub-filter,
the one of its winning stage (`priority_group`) — design §4.2 п.6.
"""

from __future__ import annotations

from datetime import date, datetime

from potential.models.enums import (
    CardMode,
    FilterCategory,
    PriorityGroup,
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
from potential.services.track_state.filter_predicates import (
    CATEGORY_SUBS,
    compute_sub_counts,
    matches_sub_filter,
)


def _row(
    *,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    group: PriorityGroup = PriorityGroup.COKE,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="test",
        pipeline_added_at=datetime(2026, 4, 1),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=group,
        sort_key=(0, 0, 0.0, -1),
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_b=AnalysisTrackState(),  # transitional; field removed in D2
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
    )


class TestCategorySubs:
    def test_track_a_has_coke_and_period(self) -> None:
        subs = CATEGORY_SUBS[FilterCategory.TRACK_A]
        assert SubFilterKind.COKE in subs
        assert SubFilterKind.PERIOD in subs

    def test_track_b_has_doctor_treatment_analyses(self) -> None:
        subs = CATEGORY_SUBS[FilterCategory.TRACK_B]
        assert SubFilterKind.DOCTOR in subs
        assert SubFilterKind.TREATMENT in subs
        assert SubFilterKind.ANALYSES in subs

    def test_track_d_has_flight_and_dif(self) -> None:
        subs = CATEGORY_SUBS[FilterCategory.TRACK_D]
        assert SubFilterKind.FLIGHT in subs
        assert SubFilterKind.DIF in subs

    def test_single_icon_categories_not_in_mapping(self) -> None:
        assert FilterCategory.NEW not in CATEGORY_SUBS
        assert FilterCategory.TRACK_C not in CATEGORY_SUBS
        assert FilterCategory.IDLE not in CATEGORY_SUBS


class TestMatchesSubFilter:
    def test_coke_matches_coke_active(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(kind=CokeKind.ACTIVE),
        )
        assert matches_sub_filter(SubFilterKind.COKE, row) is True

    def test_started_empty_does_not_match_coke(self) -> None:
        """S31: STARTED+EMPTY (period came, coke not started) is not COKE."""
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 13)),
            coke=CokeState(),
        )
        assert matches_sub_filter(SubFilterKind.COKE, row) is False

    def test_coke_rejects_waiting_period(self) -> None:
        row = _row(period=PeriodState(kind=PeriodKind.WAITING), coke=CokeState())
        assert matches_sub_filter(SubFilterKind.COKE, row) is False

    def test_period_matches_waiting_period(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20)),
            coke=CokeState(),
        )
        assert matches_sub_filter(SubFilterKind.PERIOD, row) is True

    def test_period_rejects_coke_active(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(kind=CokeKind.ACTIVE),
        )
        assert matches_sub_filter(SubFilterKind.PERIOD, row) is False

    def test_donor_matches_doctor_2nd_winner_not_doctor(self) -> None:
        # design §4.2 п.6: a донор (врач2) row matches DONOR only, never DOCTOR.
        row = _row(group=PriorityGroup.DOCTOR_2ND)
        assert matches_sub_filter(SubFilterKind.DONOR, row) is True
        assert matches_sub_filter(SubFilterKind.DOCTOR, row) is False

    def test_doctor_matches_doctor_1st_winner(self) -> None:
        row = _row(group=PriorityGroup.DOCTOR_1ST)
        assert matches_sub_filter(SubFilterKind.DOCTOR, row) is True

    def test_doctor_rejects_plain_analysis(self) -> None:
        row = _row(group=PriorityGroup.ANALYSES)
        assert matches_sub_filter(SubFilterKind.DOCTOR, row) is False

    def test_treatment_matches_treatment_winner(self) -> None:
        row = _row(group=PriorityGroup.TREATMENT)
        assert matches_sub_filter(SubFilterKind.TREATMENT, row) is True

    def test_analyses_matches_plain_analysis(self) -> None:
        row = _row(group=PriorityGroup.ANALYSES)
        assert matches_sub_filter(SubFilterKind.ANALYSES, row) is True

    def test_analyses_rejects_doctor_1st_winner(self) -> None:
        row = _row(group=PriorityGroup.DOCTOR_1ST)
        assert matches_sub_filter(SubFilterKind.ANALYSES, row) is False

    def test_flight_matches_rescheduled_flight(self) -> None:
        row = _row(
            track_d=DifTrackState(
                flight_phase="rescheduled",
                flight_date=date(2026, 6, 1),
            ),
        )
        assert matches_sub_filter(SubFilterKind.FLIGHT, row) is True

    def test_flight_rejects_dif_only(self) -> None:
        row = _row(
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=date(2026, 6, 1),
            ),
        )
        assert matches_sub_filter(SubFilterKind.FLIGHT, row) is False

    def test_dif_matches_rescheduled_dif(self) -> None:
        row = _row(
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=date(2026, 6, 1),
            ),
        )
        assert matches_sub_filter(SubFilterKind.DIF, row) is True

    def test_dif_rejects_flight(self) -> None:
        row = _row(
            track_d=DifTrackState(
                flight_phase="rescheduled",
                flight_date=date(2026, 6, 1),
            ),
        )
        assert matches_sub_filter(SubFilterKind.DIF, row) is False


class TestComputeSubCounts:
    def test_track_a_counts(self) -> None:
        rows = [
            _row(
                period=PeriodState(kind=PeriodKind.STARTED),
                coke=CokeState(kind=CokeKind.ACTIVE),
            ),
            _row(
                period=PeriodState(kind=PeriodKind.STARTED),
                coke=CokeState(kind=CokeKind.ACTIVE),
            ),
            _row(
                period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20)),
                coke=CokeState(),
            ),
        ]
        counts = compute_sub_counts(rows, FilterCategory.TRACK_A)
        assert counts[SubFilterKind.COKE] == 2
        assert counts[SubFilterKind.PERIOD] == 1

    def test_single_icon_returns_empty(self) -> None:
        rows = [_row()]
        counts = compute_sub_counts(rows, FilterCategory.NEW)
        assert counts == {}


class TestPeriodExcludesActiveCoke:
    """S51 Bug 2: period sub-filter must exclude contacts with active coke."""

    def test_period_sub_filter_excludes_active_coke(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            coke=CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1)),
        )
        assert not matches_sub_filter(SubFilterKind.PERIOD, row)
        assert matches_sub_filter(SubFilterKind.COKE, row)
