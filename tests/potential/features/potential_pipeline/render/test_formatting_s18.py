"""S18a — format_candidate_state_lines uses list_visible_tracks exclusivity."""

from datetime import date, datetime, timedelta

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.formatting import (
    format_candidate_state_lines,
)
from potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState,
    DifTrackState,
    OtherTrackState,
    PeriodTrackState,
)

TODAY = date(2026, 5, 6)


@pytest.fixture(autouse=True)
def _reset_lang():
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _row(
    *,
    track_a: PeriodTrackState | None = None,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    mode: CardMode = CardMode.NORMAL,
    group: PriorityGroup = PriorityGroup.NEW,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="X",
        pipeline_added_at=datetime(2026, 4, 1),
        track_a=track_a or PeriodTrackState(),
        track_b=track_b or AnalysisTrackState(),
        track_c=track_c or OtherTrackState(),
        track_d=track_d or DifTrackState(),
        final=None,
        card_mode=mode,
        priority_group=group,
        sort_key=(0, 0, 0.0, 0),
    )


def test_new_returns_emoji_only() -> None:
    row = _row(group=PriorityGroup.NEW)
    lines = format_candidate_state_lines(row, today=TODAY)
    assert lines == ["🆕"]


def test_idle_returns_idle_line() -> None:
    row = _row(
        track_a=PeriodTrackState(kind=TrackStateKind.CLOSED_NEGATIVE, closed_at=date(2026, 4, 12)),
        group=PriorityGroup.IDLE,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "💤" in lines[0]


def test_c_active_hides_a_and_b() -> None:
    row = _row(
        track_a=PeriodTrackState(kind=TrackStateKind.COKE_ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)),
        track_b=AnalysisTrackState(kind=TrackStateKind.ANALYSIS_ACTIVE, appointment_date=TODAY + timedelta(days=5)),
        track_c=OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE, end_date=TODAY + timedelta(days=10)),
        mode=CardMode.OTHER_ACTIVE,
        group=PriorityGroup.OTHER,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "🔖" in lines[0]
    assert "💊" not in lines[0]
    assert "🧪" not in lines[0]


def test_a_and_b_parallel_two_lines() -> None:
    row = _row(
        track_a=PeriodTrackState(kind=TrackStateKind.COKE_ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)),
        track_b=AnalysisTrackState(kind=TrackStateKind.TREATMENT_ACTIVE, treatment_end_date=TODAY + timedelta(days=5)),
        group=PriorityGroup.TREATMENT,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 2


def test_determining_track_first_in_lines() -> None:
    row = _row(
        track_a=PeriodTrackState(kind=TrackStateKind.COKE_ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)),
        track_b=AnalysisTrackState(kind=TrackStateKind.TREATMENT_ACTIVE, treatment_end_date=TODAY + timedelta(days=5)),
        group=PriorityGroup.TREATMENT,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert "🤒" in lines[0]
    assert "💊" in lines[1]


def test_rejected_mode_shows_normal_tracks() -> None:
    row = _row(
        track_b=AnalysisTrackState(kind=TrackStateKind.CLOSED_NEGATIVE, closed_at=TODAY - timedelta(days=5)),
        mode=CardMode.REJECTED,
        group=PriorityGroup.IDLE,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert "🔴" not in lines[0]
    assert "💤" in lines[0]
