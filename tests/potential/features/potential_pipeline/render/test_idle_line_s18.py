"""S18a — idle line: '💤 {status} {domain_icon} {date}' per design §8.1."""

from datetime import date, datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.idle_line import build_idle_line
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
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.IDLE,
        sort_key=(0, 0, 0.0, 0),
    )


def test_closed_negative_period() -> None:
    row = _row(track_a=PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE, closed_at=date(2026, 4, 12)
    ))
    assert build_idle_line(row, TODAY) == "💤 ❌ 🌙 12 апреля"


def test_closed_success_coke() -> None:
    row = _row(track_a=PeriodTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        closed_at=date(2026, 4, 5),
        coke_total_days=21,
    ))
    assert build_idle_line(row, TODAY) == "💤 ✅ 💊 5 апреля"


def test_closed_negative_treatment() -> None:
    row = _row(track_b=AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        closed_at=date(2026, 4, 8),
        treatment_end_date=date(2026, 4, 8),
    ))
    assert build_idle_line(row, TODAY) == "💤 ❌ 🤒 8 апреля"


def test_closed_success_analyses() -> None:
    row = _row(track_b=AnalysisTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS, closed_at=date(2026, 4, 8)
    ))
    assert build_idle_line(row, TODAY) == "💤 ✅ 🧪 8 апреля"


def test_closed_negative_other() -> None:
    row = _row(track_c=OtherTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE, closed_at=date(2026, 3, 30)
    ))
    assert build_idle_line(row, TODAY) == "💤 ❌ 🔖 30 марта"


def test_closed_success_other() -> None:
    row = _row(track_c=OtherTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS, closed_at=date(2026, 3, 30)
    ))
    assert build_idle_line(row, TODAY) == "💤 ✅ 🔖 30 марта"


def test_dif_injected() -> None:
    row = _row(track_d=DifTrackState(
        dif_phase="injected", dif_date=date(2026, 4, 22)
    ))
    assert build_idle_line(row, TODAY) == "💤 ✅ 💉 22 апреля"


def test_dif_skipped() -> None:
    row = _row(track_d=DifTrackState(
        dif_phase="skipped", dif_date=date(2026, 4, 22)
    ))
    assert build_idle_line(row, TODAY) == "💤 ❌ 💉 22 апреля"


def test_most_recent_close_wins() -> None:
    row = _row(
        track_a=PeriodTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE, closed_at=date(2026, 3, 20)
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS, closed_at=date(2026, 4, 15)
        ),
    )
    assert build_idle_line(row, TODAY) == "💤 ✅ 🧪 15 апреля"


def test_no_closed_tracks_fallback() -> None:
    row = _row()
    result = build_idle_line(row, TODAY)
    assert "💤" in result


def test_uz_language() -> None:
    token = _lang_var.set("uz")
    try:
        row = _row(track_a=PeriodTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE, closed_at=date(2026, 4, 12)
        ))
        assert build_idle_line(row, TODAY) == "💤 ❌ 🌙 12 aprel"
    finally:
        _lang_var.reset(token)
