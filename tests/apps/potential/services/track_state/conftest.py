"""Shared CandidateRow factories for track-state / gate-verdict tests.

Mirrors the private `_row` helper in test_sort_key.py but exposed as fixtures so
the gate-verdict + track_days_to_event tests build rows in the idle / fresh /
active states without re-deriving the construction order (PM-S11-24).
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import date, datetime, timedelta

import pytest

from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.priority import compute_priority_group
from apps.potential.services.track_state.sort_key import compute_sort_key

GATE_TODAY = date(2026, 6, 6)


def _build_row(
    rid: int,
    *,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    is_fresh_cycle: bool = True,
    today: date = GATE_TODAY,
) -> CandidateRow:
    base = CandidateRow(
        id=rid,
        name=f"row-{rid}",
        pipeline_added_at=datetime(2026, 4, 1) + timedelta(days=rid),
        period=PeriodState(),
        coke=CokeState(),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        is_fresh_cycle=is_fresh_cycle,
        analyses=AnalysesState(),
        doctor_1st=Doctor1stState(),
        doctor_2nd=Doctor2ndState(),
        treatment=TreatmentState(),
    )
    group = compute_priority_group(base)
    with_group = copy.replace(base, priority_group=group)
    return copy.replace(with_group, sort_key=compute_sort_key(with_group, today))


@pytest.fixture
def make_active_track_c_row() -> Callable[..., CandidateRow]:
    def factory(*, end_date: date, rid: int = 1) -> CandidateRow:
        return _build_row(
            rid,
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE, end_date=end_date
            ),
        )

    return factory


@pytest.fixture
def make_two_active_tracks_row() -> Callable[..., CandidateRow]:
    """Row with two ACTIVE tracks (C + D) at independent days-to-event.

    Lets the gate-verdict test exercise the multi-track branch of
    `min_open_action_days` (a single-track row can't distinguish min from max).
    """

    def factory(*, c_end_date: date, d_dif_date: date, rid: int = 1) -> CandidateRow:
        return _build_row(
            rid,
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE, end_date=c_end_date
            ),
            track_d=DifTrackState(dif_phase="rescheduled", dif_date=d_dif_date),
        )

    return factory


@pytest.fixture
def make_fresh_cycle_row() -> Callable[..., CandidateRow]:
    def factory(rid: int = 1) -> CandidateRow:
        return _build_row(rid, is_fresh_cycle=True)

    return factory


@pytest.fixture
def make_idle_row() -> Callable[..., CandidateRow]:
    def factory(rid: int = 1) -> CandidateRow:
        return _build_row(rid, is_fresh_cycle=False)

    return factory
