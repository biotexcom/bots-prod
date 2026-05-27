"""S22b §9/§12 — matched-track line promotion when filter active."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime, timedelta

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.formatting import (
    format_candidate_state_lines,
)
from potential.models.enums import (
    CardMode,
    FilterCategory,
    PriorityGroup,
    TrackBStageKind,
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

TODAY = date(2026, 5, 12)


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
    group: PriorityGroup = PriorityGroup.NEW,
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
        card_mode=CardMode.NORMAL,
        priority_group=group,
        sort_key=(0, 0, 0.0, 0),
    )


class TestFilterPromotesMatchedTrack:
    """§9/§12: filter active → matched track ↳ line first."""

    def test_track_a_filter_promotes_coke_over_treatment(self) -> None:
        """A+B active, filter TRACK_A → coke line is main."""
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
            group=PriorityGroup.TREATMENT,
        )
        lines = format_candidate_state_lines(
            row,
            today=TODAY,
            filter_=FilterCategory.TRACK_A,
        )
        assert len(lines) == 1
        assert "💊" in lines[0]

    def test_track_b_filter_treatment_still_demotes(self) -> None:
        """A+B active, filter TRACK_B → treatment demotes (S50), coke is main."""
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
            group=PriorityGroup.TREATMENT,
        )
        lines = format_candidate_state_lines(
            row,
            today=TODAY,
            filter_=FilterCategory.TRACK_B,
        )
        assert len(lines) == 1
        assert "💊" in lines[0]

    def test_no_filter_treatment_demotes(self) -> None:
        """S50: no filter → treatment demotes, coke becomes main."""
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
            group=PriorityGroup.TREATMENT,
        )
        lines = format_candidate_state_lines(row, today=TODAY)
        assert len(lines) == 1
        assert "💊" in lines[0]

    def test_filter_none_same_as_no_filter(self) -> None:
        """filter_=None is equivalent to omitting the parameter."""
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
            group=PriorityGroup.TREATMENT,
        )
        lines_default = format_candidate_state_lines(row, today=TODAY)
        lines_none = format_candidate_state_lines(row, today=TODAY, filter_=None)
        assert lines_default == lines_none

    def test_track_d_filter_promotes_dif_in_a_plus_d(self) -> None:
        """A+D active (coke + DIF), filter TRACK_D → DIF line first."""
        row = _row(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
            ),
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=TODAY + timedelta(days=15),
            ),
            group=PriorityGroup.DIF,
        )
        lines = format_candidate_state_lines(
            row,
            today=TODAY,
            filter_=FilterCategory.TRACK_D,
        )
        assert "💉" in lines[0]

    def test_new_filter_no_promotion(self) -> None:
        """NEW filter → row is 🆕, no tracks to promote."""
        row = _row(group=PriorityGroup.NEW)
        lines = format_candidate_state_lines(
            row,
            today=TODAY,
            filter_=FilterCategory.NEW,
        )
        assert lines == ["🆕"]

    def test_filter_matched_letter_not_in_visible(self) -> None:
        """If filter matches track A but row only has visible B, no promotion."""
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                analyses_kind=TrackBStageKind.ACTIVE,
                appointment_date=TODAY + timedelta(days=5),
            ),
            group=PriorityGroup.ANALYSES,
        )
        lines = format_candidate_state_lines(
            row,
            today=TODAY,
            filter_=FilterCategory.TRACK_A,
        )
        assert "🧪" in lines[0]
