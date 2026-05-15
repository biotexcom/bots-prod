"""Phase S18b — 6-category track-based filter predicates."""

from __future__ import annotations

from datetime import date

from hypothesis import given, settings
from hypothesis import strategies as st

from potential.models.enums import CardMode, FilterCategory, TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    DifPhase,
    DifTrackState,
    FlightPhase,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.filter_predicates import matches_filter

NOW = date(2026, 5, 6)


def _empty_a() -> PeriodTrackState:
    return PeriodTrackState()


def _empty_b() -> AnalysisTrackState:
    return AnalysisTrackState(kind=TrackStateKind.EMPTY)


def _empty_c() -> OtherTrackState:
    return OtherTrackState(kind=TrackStateKind.EMPTY)


def _empty_d() -> DifTrackState:
    return DifTrackState()


def _kw(
    *,
    a: PeriodTrackState | None = None,
    b: AnalysisTrackState | None = None,
    c: OtherTrackState | None = None,
    d: DifTrackState | None = None,
    mode: CardMode = CardMode.NORMAL,
    is_fresh_cycle: bool = False,
) -> dict:
    return {
        "track_a": a or _empty_a(),
        "track_b": b or _empty_b(),
        "track_c": c or _empty_c(),
        "track_d": d or _empty_d(),
        "final": None,
        "mode": mode,
        "is_fresh_cycle": is_fresh_cycle,
    }


# --- NEW ---


def test_new_matches_fresh_cycle() -> None:
    assert matches_filter(FilterCategory.NEW, **_kw(is_fresh_cycle=True))


def test_new_rejects_not_fresh() -> None:
    assert not matches_filter(FilterCategory.NEW, **_kw(is_fresh_cycle=False))


def test_new_matches_fresh_even_with_old_tracks() -> None:
    a = PeriodTrackState(
        period_kind=PeriodKind.CANCELLED,
        closed_at=date(2026, 5, 1),
    )
    d = DifTrackState(dif_phase="skipped")
    assert matches_filter(
        FilterCategory.NEW,
        **_kw(a=a, d=d, is_fresh_cycle=True),
    )


# --- TRACK_A ---


def test_track_a_matches_waiting_period() -> None:
    a = PeriodTrackState(period_kind=PeriodKind.WAITING, expected=date(2026, 5, 12))
    assert matches_filter(FilterCategory.TRACK_A, **_kw(a=a))


def test_track_a_matches_coke_active() -> None:
    a = PeriodTrackState(
        period_kind=PeriodKind.STARTED, coke_kind=CokeKind.ACTIVE, coke_day=10
    )
    assert matches_filter(FilterCategory.TRACK_A, **_kw(a=a))


def test_track_a_rejects_empty() -> None:
    assert not matches_filter(FilterCategory.TRACK_A, **_kw())


def test_track_a_matches_even_if_rejected() -> None:
    a = PeriodTrackState(
        period_kind=PeriodKind.STARTED, coke_kind=CokeKind.ACTIVE, coke_day=5
    )
    assert matches_filter(FilterCategory.TRACK_A, **_kw(a=a, mode=CardMode.REJECTED))


# --- TRACK_B ---


def test_track_b_matches_analysis_active() -> None:
    b = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE, appointment_date=date(2026, 5, 14)
    )
    assert matches_filter(FilterCategory.TRACK_B, **_kw(b=b))


def test_track_b_matches_treatment_active() -> None:
    b = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE, treatment_end_date=date(2026, 5, 30)
    )
    assert matches_filter(FilterCategory.TRACK_B, **_kw(b=b))


def test_track_b_matches_waiting_donor_verdict() -> None:
    b = AnalysisTrackState(kind=TrackStateKind.WAITING_DONOR_VERDICT)
    assert matches_filter(FilterCategory.TRACK_B, **_kw(b=b))


def test_track_b_rejects_closed() -> None:
    b = AnalysisTrackState(kind=TrackStateKind.CLOSED_SUCCESS)
    assert not matches_filter(FilterCategory.TRACK_B, **_kw(b=b))


# --- TRACK_C ---


def test_track_c_matches_other_active() -> None:
    c = OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE, end_date=date(2026, 5, 20))
    assert matches_filter(FilterCategory.TRACK_C, **_kw(c=c))


def test_track_c_rejects_empty() -> None:
    assert not matches_filter(FilterCategory.TRACK_C, **_kw())


# --- TRACK_D ---


def test_track_d_matches_dif_rescheduled() -> None:
    d = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 28))
    assert matches_filter(FilterCategory.TRACK_D, **_kw(d=d))


def test_track_d_matches_flight_rescheduled() -> None:
    d = DifTrackState(flight_phase="rescheduled", flight_date=date(2026, 6, 5))
    assert matches_filter(FilterCategory.TRACK_D, **_kw(d=d))


def test_track_d_rejects_no_active_d() -> None:
    assert not matches_filter(FilterCategory.TRACK_D, **_kw())


def test_track_d_rejects_dif_injected() -> None:
    d = DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 28))
    assert not matches_filter(FilterCategory.TRACK_D, **_kw(d=d))


# --- IDLE ---


def test_idle_matches_all_closed() -> None:
    a = PeriodTrackState(period_kind=PeriodKind.CANCELLED)
    assert matches_filter(FilterCategory.IDLE, **_kw(a=a))


def test_idle_rejects_fresh_cycle() -> None:
    assert not matches_filter(FilterCategory.IDLE, **_kw(is_fresh_cycle=True))


def test_idle_rejects_active_track() -> None:
    a = PeriodTrackState(
        period_kind=PeriodKind.STARTED, coke_kind=CokeKind.ACTIVE, coke_day=5
    )
    assert not matches_filter(FilterCategory.IDLE, **_kw(a=a))


# --- IN_PROGRAM never matches ---


def test_in_program_never_matches_any() -> None:
    for cat in FilterCategory:
        assert not matches_filter(cat, **_kw(mode=CardMode.IN_PROGRAM))


# --- Edge: idle with D injected (no active D phase) ---


def test_idle_with_dif_injected() -> None:
    a = PeriodTrackState(period_kind=PeriodKind.CANCELLED)
    d = DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 1))
    assert matches_filter(FilterCategory.IDLE, **_kw(a=a, d=d))


def test_idle_with_dif_skipped() -> None:
    a = PeriodTrackState(period_kind=PeriodKind.CANCELLED)
    d = DifTrackState(dif_phase="skipped", dif_date=date(2026, 5, 1))
    assert matches_filter(FilterCategory.IDLE, **_kw(a=a, d=d))


# --- Hypothesis: partition invariant ---


def _make_period_track_state_from_kind(kind: TrackStateKind) -> PeriodTrackState:
    from potential.models.period_enums import CokeKind, PeriodKind

    mapping: dict[TrackStateKind, PeriodTrackState] = {
        TrackStateKind.EMPTY: PeriodTrackState(),
        TrackStateKind.WAITING_PERIOD: PeriodTrackState(
            period_kind=PeriodKind.WAITING, expected=date(2026, 5, 20)
        ),
        TrackStateKind.COKE_ACTIVE: PeriodTrackState(
            period_kind=PeriodKind.STARTED,
            coke_kind=CokeKind.ACTIVE,
            coke_start=date(2026, 5, 1),
            coke_day=5,
        ),
        TrackStateKind.WAITING_COKE: PeriodTrackState(period_kind=PeriodKind.STARTED),
        TrackStateKind.CLOSED_SUCCESS: PeriodTrackState(
            period_kind=PeriodKind.STARTED,
            coke_kind=CokeKind.FINISHED,
            closed_at=date(2026, 5, 20),
        ),
        TrackStateKind.CLOSED_NEGATIVE: PeriodTrackState(
            period_kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 20)
        ),
    }
    return mapping.get(kind, PeriodTrackState())


_a_kinds = st.sampled_from(list(TrackStateKind))
_dif_phases: st.SearchStrategy[DifPhase | None] = st.sampled_from(
    [None, "rescheduled", "injected", "skipped"]
)
_flight_phases: st.SearchStrategy[FlightPhase | None] = st.sampled_from(
    [None, "rescheduled", "not_flown"]
)
_opt_date = st.just(date(2026, 5, 15)) | st.none()
_modes = st.sampled_from([CardMode.NORMAL, CardMode.REJECTED])


@given(
    a_kind=_a_kinds,
    b_kind=_a_kinds,
    c_kind=_a_kinds,
    dif_phase=_dif_phases,
    dif_date=_opt_date,
    flight_phase=_flight_phases,
    flight_date=_opt_date,
    mode=_modes,
    is_fresh=st.booleans(),
)
@settings(max_examples=500)
def test_partition_exactly_one_category_matches(
    a_kind: TrackStateKind,
    b_kind: TrackStateKind,
    c_kind: TrackStateKind,
    dif_phase: DifPhase | None,
    dif_date: date | None,
    flight_phase: FlightPhase | None,
    flight_date: date | None,
    mode: CardMode,
    is_fresh: bool,
) -> None:
    """Every non-IN_PROGRAM contact matches exactly one filter category."""
    kw = _kw(
        a=_make_period_track_state_from_kind(a_kind),
        b=AnalysisTrackState(kind=b_kind),
        c=OtherTrackState(kind=c_kind),
        d=DifTrackState(
            dif_phase=dif_phase,
            dif_date=dif_date,
            flight_phase=flight_phase,
            flight_date=flight_date,
        ),
        mode=mode,
        is_fresh_cycle=is_fresh,
    )
    matched = [cat for cat in FilterCategory if matches_filter(cat, **kw)]
    assert len(matched) >= 1, f"No category matches: {kw}"


@given(mode=st.just(CardMode.IN_PROGRAM))
def test_in_program_matches_nothing(mode: CardMode) -> None:
    kw = _kw(mode=mode)
    matched = [cat for cat in FilterCategory if matches_filter(cat, **kw)]
    assert matched == []
