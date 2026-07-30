"""S18a — format_candidate_state_lines uses list_visible_tracks exclusivity.

Track B read from per-stage boxes (design §4, Level 1).
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime, timedelta

import pytest

from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from libs.core.i18n import _lang_var
from tests.apps.potential.features.potential_pipeline.render.state_line_helper import (
    format_candidate_state_lines,
)

TODAY = date(2026, 5, 6)


@pytest.fixture(autouse=True)
def _reset_lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _row(  # noqa: PLR0913 — a stub row carries one optional slot per track state
    *,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    analyses: AnalysesState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
    treatment: TreatmentState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    mode: CardMode = CardMode.NORMAL,
    group: PriorityGroup = PriorityGroup.NEW,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="X",
        pipeline_added_at=datetime(2026, 4, 1),
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
        final=None,
        card_mode=mode,
        priority_group=group,
        sort_key=(0, 0, 0.0, 0),
        analyses=analyses or AnalysesState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
        treatment=treatment or TreatmentState(),
    )


def test_new_returns_emoji_only() -> None:
    row = _row(group=PriorityGroup.NEW)
    lines = format_candidate_state_lines(row, today=TODAY)
    assert lines == ["🆕"]


def test_idle_returns_idle_line() -> None:
    row = _row(
        period=PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 4, 12)),
        coke=CokeState(),
        group=PriorityGroup.IDLE,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "💤" in lines[0]


def test_c_active_parallel_main_line_is_highest_priority() -> None:
    row = _row(
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=CokeState(
            kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
        ),
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=TODAY + timedelta(days=5),
        ),
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE, end_date=TODAY + timedelta(days=10)
        ),
        mode=CardMode.OTHER_ACTIVE,
        group=PriorityGroup.OTHER,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "🧪" in lines[0]


def test_a_and_b_parallel_one_main_line() -> None:
    row = _row(
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=CokeState(
            kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
        ),
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=TODAY + timedelta(days=5),
        ),
        group=PriorityGroup.TREATMENT,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "💊" in lines[0]


def test_determining_track_first_in_main_line() -> None:
    row = _row(
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=CokeState(
            kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
        ),
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=TODAY + timedelta(days=5),
        ),
        group=PriorityGroup.TREATMENT,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "💊" in lines[0]


def test_rejected_mode_shows_normal_tracks() -> None:
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.CLOSED_NEGATIVE, closed_at=TODAY - timedelta(days=5)
        ),
        mode=CardMode.REJECTED,
        group=PriorityGroup.IDLE,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert "🔴" not in lines[0]
    assert "💤" in lines[0]


# --- S19b §12: expandable text appended after track lines ---


def test_treatment_active_one_line(self: object = None) -> None:
    row = _row(
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=TODAY + timedelta(days=5),
        ),
        group=PriorityGroup.TREATMENT,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "🤒" in lines[0]


def test_treatment_active_no_short_no_extra_line() -> None:
    row = _row(
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=TODAY + timedelta(days=5),
        ),
        group=PriorityGroup.TREATMENT,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "🤒" in lines[0]


def test_other_active_one_line() -> None:
    row = _row(
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            end_date=TODAY + timedelta(days=10),
        ),
        mode=CardMode.OTHER_ACTIVE,
        group=PriorityGroup.OTHER,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "🔖" in lines[0]


def test_dif_rescheduled_one_line() -> None:
    row = _row(
        track_d=DifTrackState(
            dif_phase="rescheduled",
            dif_date=TODAY + timedelta(days=20),
        ),
        group=PriorityGroup.DIF,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "💉" in lines[0]


def test_idle_negative_appends_short_line() -> None:
    row = _row(
        track_c=OtherTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            closed_at=TODAY - timedelta(days=10),
            description_ru="муж против",
            description_uz="eri qarshi",
        ),
        group=PriorityGroup.IDLE,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 2
    assert "💤" in lines[0]
    assert lines[1] == "<blockquote expandable>муж против</blockquote>"


def test_idle_success_no_short_line() -> None:
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.CLOSED_SUCCESS,
            closed_at=TODAY - timedelta(days=5),
        ),
        group=PriorityGroup.IDLE,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "💤" in lines[0]


def test_analysis_active_no_short_line() -> None:
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=TODAY + timedelta(days=5),
        ),
        group=PriorityGroup.ANALYSES,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "🧪" in lines[0]


def test_donor_verdict_one_line() -> None:
    row = _row(
        doctor_2nd=Doctor2ndState(
            kind=TrackBStageKind.ACTIVE,
            scheduled_date=TODAY + timedelta(days=15),
        ),
        group=PriorityGroup.DOCTOR_2ND,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "🥼🥼" in lines[0]
