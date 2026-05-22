"""S47 — format_candidate_view returns CandidateListView."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime, timedelta

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.formatting import (
    CandidateListView,
    ListExpandable,
    _any_track_overdue,
    format_candidate_view,
)
from potential.models.enums import CardMode, FilterCategory, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)

TODAY = date(2026, 5, 22)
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
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    group: PriorityGroup = PriorityGroup.ANALYSES,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="X",
        pipeline_added_at=_TS,
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_b=track_b or AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=group,
        sort_key=(0, 0, 0.0, 0),
    )


class TestFormatCandidateViewOneLine:
    def test_single_track_one_line(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                substage="appointment",
                appointment_date=TODAY + timedelta(days=3),
            ),
        )
        view = format_candidate_view(row, TODAY)
        assert view is not None
        assert "🧪" in view.main_line
        assert view.expandables == []

    def test_two_tracks_highest_priority_wins(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                treatment_end_date=TODAY + timedelta(days=5),
                full_ru="лечение",
            ),
            period=PeriodState(kind=PeriodKind.WAITING, expected=TODAY + timedelta(days=10)),
            group=PriorityGroup.TREATMENT,
        )
        view = format_candidate_view(row, TODAY)
        assert view is not None
        assert "🤒" in view.main_line

    def test_returns_none_when_no_visible_tracks(self) -> None:
        row = _row()
        assert format_candidate_view(row, TODAY) is None


class TestExpandables:
    def test_main_track_own_full_text_no_icon(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                treatment_end_date=TODAY + timedelta(days=5),
                full_ru="антибиотики",
                full_uz="antibiotiklar",
            ),
        )
        view = format_candidate_view(row, TODAY)
        assert view is not None
        assert len(view.expandables) == 1
        assert view.expandables[0].icon == ""
        assert view.expandables[0].full_ru == "антибиотики"

    def test_secondary_track_full_text_has_icon(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                substage="appointment",
                appointment_date=TODAY + timedelta(days=3),
            ),
            period=PeriodState(
                kind=PeriodKind.WAITING,
                expected=TODAY + timedelta(days=10),
                full_ru="ожидание",
            ),
        )
        view = format_candidate_view(row, TODAY)
        assert view is not None
        exps_with_icon = [e for e in view.expandables if e.icon]
        assert len(exps_with_icon) >= 1


class TestFilterPromotion:
    def test_filtered_track_becomes_main(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.WAITING, expected=TODAY + timedelta(days=10)),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                substage="appointment",
                appointment_date=TODAY + timedelta(days=3),
            ),
            group=PriorityGroup.ANALYSES,
        )
        view = format_candidate_view(row, TODAY, filter_=FilterCategory.TRACK_A)
        assert view is not None
        assert "🌙" in view.main_line


class TestAnyTrackOverdue:
    def test_period_overdue(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.WAITING, expected=TODAY - timedelta(days=1)),
        )
        assert _any_track_overdue(row, TODAY) is True

    def test_coke_overdue(self) -> None:
        row = _row(
            coke=CokeState(kind=CokeKind.ACTIVE, coke_day=22),
        )
        assert _any_track_overdue(row, TODAY) is True

    def test_track_b_overdue(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                overdue_days=1,
            ),
        )
        assert _any_track_overdue(row, TODAY) is True

    def test_track_c_overdue(self) -> None:
        row = _row(
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                overdue_days=2,
            ),
        )
        assert _any_track_overdue(row, TODAY) is True

    def test_track_d_flight_overdue(self) -> None:
        row = _row(
            track_d=DifTrackState(
                flight_phase="rescheduled",
                flight_date=TODAY - timedelta(days=1),
            ),
        )
        assert _any_track_overdue(row, TODAY) is True

    def test_track_d_dif_overdue(self) -> None:
        row = _row(
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=TODAY - timedelta(days=1),
            ),
        )
        assert _any_track_overdue(row, TODAY) is True

    def test_nothing_overdue(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                substage="appointment",
                appointment_date=TODAY + timedelta(days=3),
            ),
        )
        assert _any_track_overdue(row, TODAY) is False
