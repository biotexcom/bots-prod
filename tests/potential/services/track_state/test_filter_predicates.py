"""Phase S11 — 5-category filter predicate dispatch."""

from __future__ import annotations

from datetime import date

from hypothesis import given
from hypothesis import strategies as st

from potential.models.enums import CardMode, FilterCategory, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.filter_predicates import matches_filter

NOW = date(2026, 4, 26)


def _empty_a() -> PeriodTrackState:
    return PeriodTrackState(kind=TrackStateKind.EMPTY)


def _empty_b() -> AnalysisTrackState:
    return AnalysisTrackState(kind=TrackStateKind.EMPTY)


def _empty_c() -> OtherTrackState:
    return OtherTrackState(kind=TrackStateKind.EMPTY)


# ------------------- TODAY_INBOX (new + overdue + today events) --------------


def test_today_inbox_matches_brand_new_all_empty() -> None:
    assert matches_filter(
        FilterCategory.TODAY_INBOX,
        track_a=_empty_a(),
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


def test_today_inbox_matches_overdue_period() -> None:
    a = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 20),
        overdue_days=6,
    )
    assert matches_filter(
        FilterCategory.TODAY_INBOX,
        track_a=a,
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


def test_today_inbox_matches_period_expected_today() -> None:
    a = PeriodTrackState(kind=TrackStateKind.WAITING_PERIOD, expected=NOW)
    assert matches_filter(
        FilterCategory.TODAY_INBOX,
        track_a=a,
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


def test_today_inbox_matches_coke_day_21() -> None:
    a = PeriodTrackState(kind=TrackStateKind.COKE_ACTIVE, coke_day=21)
    assert matches_filter(
        FilterCategory.TODAY_INBOX,
        track_a=a,
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


def test_today_inbox_matches_analyses_appointment_today() -> None:
    b = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=NOW,
    )
    assert matches_filter(
        FilterCategory.TODAY_INBOX,
        track_a=_empty_a(),
        track_b=b,
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


def test_today_inbox_does_not_match_period_in_future_no_overdue() -> None:
    a = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 5, 5),
    )
    assert not matches_filter(
        FilterCategory.TODAY_INBOX,
        track_a=a,
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


# ------------------- PERIOD --------------------------------------------------


def test_period_matches_waiting_period() -> None:
    a = PeriodTrackState(kind=TrackStateKind.WAITING_PERIOD)
    assert matches_filter(
        FilterCategory.PERIOD,
        track_a=a,
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


def test_period_matches_coke_active() -> None:
    a = PeriodTrackState(kind=TrackStateKind.COKE_ACTIVE)
    assert matches_filter(
        FilterCategory.PERIOD,
        track_a=a,
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


def test_period_does_not_match_only_analyses_active() -> None:
    b = AnalysisTrackState(kind=TrackStateKind.ANALYSIS_ACTIVE)
    assert not matches_filter(
        FilterCategory.PERIOD,
        track_a=_empty_a(),
        track_b=b,
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


# ------------------- ANALYSES ------------------------------------------------


def test_analyses_matches_active_or_treatment() -> None:
    b1 = AnalysisTrackState(kind=TrackStateKind.ANALYSIS_ACTIVE)
    b2 = AnalysisTrackState(kind=TrackStateKind.TREATMENT_ACTIVE)
    for b in (b1, b2):
        assert matches_filter(
            FilterCategory.ANALYSES,
            track_a=_empty_a(),
            track_b=b,
            track_c=_empty_c(),
            final=None,
            mode=CardMode.NORMAL,
            now=NOW,
        )


def test_analyses_does_not_match_period_only() -> None:
    a = PeriodTrackState(kind=TrackStateKind.WAITING_PERIOD)
    assert not matches_filter(
        FilterCategory.ANALYSES,
        track_a=a,
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


# ------------------- IDLE ----------------------------------------------------


def test_idle_matches_when_all_tracks_closed() -> None:
    a = PeriodTrackState(kind=TrackStateKind.CLOSED_SUCCESS)
    b = AnalysisTrackState(kind=TrackStateKind.CLOSED_SUCCESS)
    assert matches_filter(
        FilterCategory.IDLE,
        track_a=a,
        track_b=b,
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


def test_idle_does_not_match_when_all_empty() -> None:
    """NEW (all empty) is captured by TODAY_INBOX, not IDLE."""
    assert not matches_filter(
        FilterCategory.IDLE,
        track_a=_empty_a(),
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


# ------------------- FINALS (rejected + not_joined merged) ------------------


def test_finals_matches_rejected_mode() -> None:
    assert matches_filter(
        FilterCategory.FINALS,
        track_a=_empty_a(),
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.REJECTED,
        now=NOW,
    )


def test_finals_matches_not_joined_mode() -> None:
    assert matches_filter(
        FilterCategory.FINALS,
        track_a=_empty_a(),
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NOT_JOINED,
        now=NOW,
    )


def test_finals_does_not_match_normal_mode() -> None:
    assert not matches_filter(
        FilterCategory.FINALS,
        track_a=_empty_a(),
        track_b=_empty_b(),
        track_c=_empty_c(),
        final=None,
        mode=CardMode.NORMAL,
        now=NOW,
    )


# ------------------- IN_PROGRAM exclusion -----------------------------------


def test_in_program_state_never_matches_any_filter() -> None:
    """IN_PROGRAM contacts are excluded from the list (potential-list-ui.md)."""
    for cat in FilterCategory:
        assert not matches_filter(
            cat,
            track_a=_empty_a(),
            track_b=_empty_b(),
            track_c=_empty_c(),
            final=None,
            mode=CardMode.IN_PROGRAM,
            now=NOW,
        )


# ------------------- Hypothesis: smoke property -----------------------------


@given(
    st.sampled_from(list(TrackStateKind)),
    st.sampled_from(list(TrackStateKind)),
    st.sampled_from(list(TrackStateKind)),
    st.sampled_from(list(CardMode)),
)
def test_matches_filter_in_program_excluded(
    kind_a: TrackStateKind,
    kind_b: TrackStateKind,
    kind_c: TrackStateKind,
    mode: CardMode,
) -> None:
    """IN_PROGRAM never matches any category — strict invariant."""
    a = PeriodTrackState(kind=kind_a)
    b = AnalysisTrackState(kind=kind_b)
    c = OtherTrackState(kind=kind_c)
    if mode != CardMode.IN_PROGRAM:
        return
    for cat in FilterCategory:
        assert not matches_filter(
            cat,
            track_a=a,
            track_b=b,
            track_c=c,
            final=None,
            mode=mode,
            now=NOW,
        )
