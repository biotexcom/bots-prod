"""S54 — overdue doctor/donor + treatment demotion within Track B.

Track B read from per-stage boxes (design §4, Level 1).
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime, timedelta

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.formatting import (
    _count_overdue_tracks,
    format_candidate_view,
)
from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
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
from potential.models.treatment_state import TreatmentState

TODAY = date(2026, 5, 27)
_TS = datetime(2026, 4, 1)


@pytest.fixture(autouse=True)
def _reset_lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _row(
    *,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    analyses: AnalysesState | None = None,
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
    treatment: TreatmentState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    group: PriorityGroup = PriorityGroup.ANALYSES,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="Тест",
        pipeline_added_at=_TS,
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_b=AnalysisTrackState(),  # transitional; field removed in D2
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=group,
        sort_key=(0, 0, 0.0, 0),
        analyses=analyses or AnalysesState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
        treatment=treatment or TreatmentState(),
    )


class TestBugfix3DoctorOverdue:
    def test_doctor_1st_overdue_counted(self) -> None:
        row = _row(
            doctor_1st=Doctor1stState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=TODAY - timedelta(days=1),
            ),
        )
        assert _count_overdue_tracks(row, TODAY) >= 1

    def test_donor_verdict_overdue_counted(self) -> None:
        row = _row(
            doctor_2nd=Doctor2ndState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=TODAY - timedelta(days=1),
            ),
        )
        assert _count_overdue_tracks(row, TODAY) >= 1

    def test_doctor_1st_future_date_not_overdue(self) -> None:
        row = _row(
            doctor_1st=Doctor1stState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=TODAY + timedelta(days=1),
            ),
        )
        assert _count_overdue_tracks(row, TODAY) == 0

    def test_doctor_1st_today_not_overdue(self) -> None:
        row = _row(
            doctor_1st=Doctor1stState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=TODAY,
            ),
        )
        assert _count_overdue_tracks(row, TODAY) == 0

    def test_donor_verdict_today_not_overdue(self) -> None:
        row = _row(
            doctor_2nd=Doctor2ndState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=TODAY,
            ),
        )
        assert _count_overdue_tracks(row, TODAY) == 0


class TestBugfix4TreatmentDemotionInTrackB:
    def test_treatment_plus_analyses_shows_analyses(self) -> None:
        row = _row(
            analyses=AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=TODAY + timedelta(days=3),
            ),
            treatment=TreatmentState(
                kind=TrackBStageKind.ACTIVE,
                treatment_end_date=TODAY + timedelta(days=5),
                full_ru="антибиотики",
            ),
            group=PriorityGroup.ANALYSES,
        )
        view = format_candidate_view(row, TODAY)
        assert view is not None
        assert "🧪" in view.main_line
        assert any(e.icon == "🤒" for e in view.expandables)

    def test_treatment_plus_doctor_1st_shows_doctor(self) -> None:
        row = _row(
            doctor_1st=Doctor1stState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=TODAY + timedelta(days=2),
            ),
            treatment=TreatmentState(
                kind=TrackBStageKind.ACTIVE,
                treatment_end_date=TODAY + timedelta(days=5),
                full_ru="терапия",
            ),
            group=PriorityGroup.DOCTOR_1ST,
        )
        view = format_candidate_view(row, TODAY)
        assert view is not None
        assert "🥼" in view.main_line
        assert any(e.icon == "🤒" for e in view.expandables)
