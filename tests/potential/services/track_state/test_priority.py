"""Phase S18a — PriorityGroup + list_visible_tracks + compute_priority_group."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

from potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifPhase,
    DifTrackState,
    FlightPhase,
    OtherTrackState,
    PeriodState,
)
from potential.services.track_state.priority import (
    compute_priority_group,
    list_visible_tracks,
)

TODAY = date(2026, 5, 6)


def _row(
    *,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    mode: CardMode = CardMode.NORMAL,
    is_fresh_cycle: bool = False,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="X",
        pipeline_added_at=datetime(2026, 4, 1),
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_b=track_b or AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
        final=None,
        card_mode=mode,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        is_fresh_cycle=is_fresh_cycle,
    )


# --- list_visible_tracks ---


class TestListVisibleTracks:
    def test_c_active_parallel_with_all(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
            ),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                analyses_kind=TrackBStageKind.ACTIVE,
                appointment_date=TODAY + timedelta(days=5),
            ),
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE, end_date=TODAY + timedelta(days=10)
            ),
        )
        visible = list_visible_tracks(row)
        assert set(visible) == {"A", "B", "C"}

    def test_d_dif_plus_a_coke_both_visible(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=17, coke_start=TODAY - timedelta(days=16)
            ),
            track_d=DifTrackState(
                dif_phase="rescheduled", dif_date=TODAY + timedelta(days=5)
            ),
        )
        visible = list_visible_tracks(row)
        assert "A" in visible
        assert "D" in visible

    def test_d_dif_alone(self) -> None:
        row = _row(
            track_d=DifTrackState(
                dif_phase="rescheduled", dif_date=TODAY + timedelta(days=5)
            ),
        )
        visible = list_visible_tracks(row)
        assert visible == ["D"]

    def test_d_flight_alone(self) -> None:
        row = _row(
            track_d=DifTrackState(
                dif_phase="injected",
                dif_date=TODAY - timedelta(days=3),
                flight_phase="rescheduled",
                flight_date=TODAY + timedelta(days=10),
            ),
        )
        visible = list_visible_tracks(row)
        assert visible == ["D"]

    def test_a_and_b_parallel_no_c_no_d(self) -> None:
        row = _row(
            period=PeriodState(
                kind=PeriodKind.WAITING, expected=TODAY + timedelta(days=3)
            ),
            coke=CokeState(),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                analyses_kind=TrackBStageKind.ACTIVE,
                appointment_date=TODAY + timedelta(days=5),
            ),
        )
        visible = list_visible_tracks(row)
        assert set(visible) == {"A", "B"}

    def test_a_alone(self) -> None:
        row = _row(
            period=PeriodState(
                kind=PeriodKind.WAITING, expected=TODAY + timedelta(days=3)
            ),
            coke=CokeState(),
        )
        visible = list_visible_tracks(row)
        assert visible == ["A"]

    def test_b_alone(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                treatment_kind=TrackBStageKind.ACTIVE,
                treatment_end_date=TODAY + timedelta(days=5),
            ),
        )
        visible = list_visible_tracks(row)
        assert visible == ["B"]

    def test_started_empty_not_visible_as_a(self) -> None:
        """S31: STARTED+EMPTY (period came, coke not started) is not active."""
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED, period_date=TODAY),
            coke=CokeState(),
        )
        visible = list_visible_tracks(row)
        assert visible == []

    def test_all_empty_returns_empty(self) -> None:
        row = _row()
        visible = list_visible_tracks(row)
        assert visible == []

    def test_all_closed_returns_empty(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(kind=CokeKind.FINISHED),
            track_b=AnalysisTrackState(kind=TrackStateKind.CLOSED_NEGATIVE),
        )
        visible = list_visible_tracks(row)
        assert visible == []

    def test_d_dif_with_b_active_both_visible(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                analyses_kind=TrackBStageKind.ACTIVE,
                appointment_date=TODAY + timedelta(days=5),
            ),
            track_d=DifTrackState(
                dif_phase="rescheduled", dif_date=TODAY + timedelta(days=3)
            ),
        )
        visible = list_visible_tracks(row)
        assert set(visible) == {"B", "D"}

    def test_d_flight_plus_a_coke_both_visible(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=19, coke_start=TODAY - timedelta(days=18)
            ),
            track_d=DifTrackState(
                dif_phase="injected",
                dif_date=TODAY - timedelta(days=1),
                flight_phase="rescheduled",
                flight_date=TODAY + timedelta(days=10),
            ),
        )
        visible = list_visible_tracks(row)
        assert set(visible) == {"A", "D"}

    def test_waiting_donor_verdict_alone(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.WAITING_DONOR_VERDICT,
                doctor_2nd_kind=TrackBStageKind.ACTIVE,
                donor_verdict_at=TODAY + timedelta(days=5),
            ),
        )
        visible = list_visible_tracks(row)
        assert visible == ["B"]


# --- compute_priority_group ---


class TestComputePriorityGroup:
    def test_fresh_cycle_is_new(self) -> None:
        row = _row(is_fresh_cycle=True)
        assert compute_priority_group(row) == PriorityGroup.NEW

    def test_all_closed_is_idle(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.FINISHED, closed_at=TODAY - timedelta(days=10)
            ),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_NEGATIVE, closed_at=TODAY - timedelta(days=5)
            ),
        )
        assert compute_priority_group(row) == PriorityGroup.IDLE

    def test_waiting_period_groups_correctly(self) -> None:
        row = _row(
            period=PeriodState(
                kind=PeriodKind.WAITING, expected=TODAY + timedelta(days=3)
            ),
            coke=CokeState(),
        )
        assert compute_priority_group(row) == PriorityGroup.WAITING_PERIOD

    def test_coke_active(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
            ),
        )
        assert compute_priority_group(row) == PriorityGroup.COKE

    def test_analysis_active(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                analyses_kind=TrackBStageKind.ACTIVE,
                appointment_date=TODAY + timedelta(days=2),
            )
        )
        assert compute_priority_group(row) == PriorityGroup.ANALYSES

    def test_doctor_1st_via_substage(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                doctor_1st_kind=TrackBStageKind.ACTIVE,
                substage="doctor_1st_waiting",
            )
        )
        assert compute_priority_group(row) == PriorityGroup.DOCTOR_1ST

    def test_doctor_1st_via_kind(self) -> None:
        from potential.models.enums import TrackBStageKind

        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                doctor_1st_kind=TrackBStageKind.ACTIVE,
            )
        )
        assert compute_priority_group(row) == PriorityGroup.DOCTOR_1ST

    def test_treatment_active(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                treatment_end_date=TODAY + timedelta(days=5),
                treatment_kind=TrackBStageKind.ACTIVE,
            )
        )
        assert compute_priority_group(row) == PriorityGroup.TREATMENT

    def test_waiting_donor_verdict(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.WAITING_DONOR_VERDICT,
                doctor_2nd_kind=TrackBStageKind.ACTIVE,
                donor_verdict_at=TODAY + timedelta(days=5),
            )
        )
        assert compute_priority_group(row) == PriorityGroup.DOCTOR_2ND

    def test_started_empty_is_idle(self) -> None:
        """S31: period started but coke not yet → IDLE (not active)."""
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED, period_date=TODAY),
            coke=CokeState(),
        )
        assert compute_priority_group(row) == PriorityGroup.IDLE

    def test_other_active(self) -> None:
        row = _row(
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE, end_date=TODAY + timedelta(days=10)
            ),
            mode=CardMode.OTHER_ACTIVE,
        )
        assert compute_priority_group(row) == PriorityGroup.OTHER

    def test_dif_rescheduled(self) -> None:
        row = _row(
            track_d=DifTrackState(
                dif_phase="rescheduled", dif_date=TODAY + timedelta(days=5)
            )
        )
        assert compute_priority_group(row) == PriorityGroup.DIF

    def test_flight_rescheduled(self) -> None:
        row = _row(
            track_d=DifTrackState(
                dif_phase="injected",
                dif_date=TODAY - timedelta(days=3),
                flight_phase="rescheduled",
                flight_date=TODAY + timedelta(days=10),
            )
        )
        assert compute_priority_group(row) == PriorityGroup.FINAL

    def test_multi_track_treatment_demoted_to_coke(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
            ),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                treatment_kind=TrackBStageKind.ACTIVE,
                treatment_end_date=TODAY + timedelta(days=5),
            ),
        )
        assert compute_priority_group(row) == PriorityGroup.COKE

    def test_c_active_with_coke_groups_to_coke(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
            ),
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE, end_date=TODAY + timedelta(days=10)
            ),
            mode=CardMode.OTHER_ACTIVE,
        )
        assert compute_priority_group(row) == PriorityGroup.COKE

    def test_rejected_mode_no_special_group(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_NEGATIVE, closed_at=TODAY - timedelta(days=5)
            ),
            mode=CardMode.REJECTED,
        )
        assert compute_priority_group(row) == PriorityGroup.IDLE

    def test_dif_plus_coke_group_is_dif(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=17, coke_start=TODAY - timedelta(days=16)
            ),
            track_d=DifTrackState(
                dif_phase="rescheduled", dif_date=TODAY + timedelta(days=5)
            ),
        )
        assert compute_priority_group(row) == PriorityGroup.DIF

    def test_d_closed_is_idle(self) -> None:
        row = _row(
            track_d=DifTrackState(
                dif_phase="injected", dif_date=TODAY - timedelta(days=5)
            ),
        )
        assert compute_priority_group(row) == PriorityGroup.IDLE


# --- Hierarchy ordering ---


def test_priority_group_ordering() -> None:
    assert PriorityGroup.NEW < PriorityGroup.FINAL
    assert PriorityGroup.FINAL < PriorityGroup.DIF
    assert PriorityGroup.DIF < PriorityGroup.TREATMENT
    assert PriorityGroup.TREATMENT < PriorityGroup.DOCTOR_1ST
    assert PriorityGroup.DOCTOR_1ST < PriorityGroup.DOCTOR_2ND
    assert PriorityGroup.DOCTOR_2ND < PriorityGroup.ANALYSES
    assert PriorityGroup.ANALYSES < PriorityGroup.COKE
    assert PriorityGroup.COKE < PriorityGroup.WAITING_PERIOD
    assert PriorityGroup.WAITING_PERIOD < PriorityGroup.OTHER
    assert PriorityGroup.OTHER < PriorityGroup.IDLE


# --- Hypothesis: priority group is always a valid enum member ---


def _make_period_coke_from_kind(kind: TrackStateKind) -> tuple[PeriodState, CokeState]:
    from potential.models.period_enums import CokeKind, PeriodKind

    mapping: dict[TrackStateKind, tuple[PeriodState, CokeState]] = {
        TrackStateKind.EMPTY: (PeriodState(), CokeState()),
        TrackStateKind.WAITING_PERIOD: (
            PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20)),
            CokeState(),
        ),
        TrackStateKind.COKE_ACTIVE: (
            PeriodState(kind=PeriodKind.STARTED),
            CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=date(2026, 5, 1),
                coke_day=5,
            ),
        ),
        TrackStateKind.WAITING_COKE: (
            PeriodState(kind=PeriodKind.STARTED),
            CokeState(),
        ),
        TrackStateKind.CLOSED_SUCCESS: (
            PeriodState(kind=PeriodKind.STARTED),
            CokeState(kind=CokeKind.FINISHED, closed_at=date(2026, 5, 20)),
        ),
        TrackStateKind.CLOSED_NEGATIVE: (
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 20)),
            CokeState(),
        ),
    }
    return mapping.get(kind, (PeriodState(), CokeState()))


_a_kinds = st.sampled_from(list(TrackStateKind))
_dif_phases = st.sampled_from([None, "rescheduled", "injected", "skipped"])
_flight_phases = st.sampled_from([None, "rescheduled", "not_flown"])
_opt_date = st.just(date(2026, 5, 15)) | st.none()


@given(
    a_kind=_a_kinds,
    b_kind=_a_kinds,
    c_kind=_a_kinds,
    dif_phase=_dif_phases,
    flight_phase=_flight_phases,
    dif_date=_opt_date,
    flight_date=_opt_date,
)
@settings(max_examples=500)
def test_priority_group_always_valid(
    a_kind: TrackStateKind,
    b_kind: TrackStateKind,
    c_kind: TrackStateKind,
    dif_phase: DifPhase | None,
    flight_phase: FlightPhase | None,
    dif_date: date | None,
    flight_date: date | None,
) -> None:
    """compute_priority_group never crashes, always returns a valid group."""
    period, coke = _make_period_coke_from_kind(a_kind)
    row = _row(
        period=period,
        coke=coke,
        track_b=AnalysisTrackState(kind=b_kind),
        track_c=OtherTrackState(kind=c_kind),
        track_d=DifTrackState(
            dif_phase=dif_phase,
            dif_date=dif_date,
            flight_phase=flight_phase,
            flight_date=flight_date,
        ),
    )
    group = compute_priority_group(row)
    assert isinstance(group, PriorityGroup)
    visible = list_visible_tracks(row)
    if not visible:
        assert group in (PriorityGroup.NEW, PriorityGroup.IDLE)
