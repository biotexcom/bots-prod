"""S18a — idle line: '💤 {status} {domain_icon} {date}' per design §8.1.

Track B closed candidates read from per-stage boxes (design §4, Level 1).
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from apps.potential.features.potential_pipeline.render.idle_line import build_idle_line
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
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

TODAY = date(2026, 5, 6)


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
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.IDLE,
        sort_key=(0, 0, 0.0, 0),
        analyses=analyses or AnalysesState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
        treatment=treatment or TreatmentState(),
    )


def test_closed_negative_period() -> None:
    row = _row(
        period=PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 4, 12)),
        coke=CokeState(),
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ❌ 🌙 12 апр."
    assert short == ""


def test_closed_success_coke() -> None:
    row = _row(
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=CokeState(
            kind=CokeKind.FINISHED, closed_at=date(2026, 4, 5), coke_total_days=21
        ),
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ✅ 💊 5 апр. 21/21"
    assert short == ""


def test_closed_negative_treatment() -> None:
    row = _row(
        treatment=TreatmentState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 8),
            treatment_end_date=date(2026, 4, 8),
        )
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ❌ 🤒 8 апр."
    assert short == ""


def test_closed_success_analyses() -> None:
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.CLOSED_SUCCESS, closed_at=date(2026, 4, 8)
        )
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ✅ 🧪 8 апр."
    assert short == ""


def test_closed_negative_other() -> None:
    row = _row(
        track_c=OtherTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE, closed_at=date(2026, 3, 30)
        )
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ❌ 🔖 30 мар."
    assert short == ""


def test_closed_success_other() -> None:
    row = _row(
        track_c=OtherTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS, closed_at=date(2026, 3, 30)
        )
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ✅ 🔖 30 мар."
    assert short == ""


def test_dif_injected() -> None:
    row = _row(track_d=DifTrackState(dif_phase="injected", dif_date=date(2026, 4, 22)))
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ✅ 💉 22 апр."
    assert short == ""


def test_dif_skipped() -> None:
    row = _row(track_d=DifTrackState(dif_phase="skipped", dif_date=date(2026, 4, 22)))
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ❌ 💉 22 апр."
    assert short == ""


def test_flight_not_flown() -> None:
    row = _row(
        track_d=DifTrackState(
            flight_phase="not_flown",
            flight_date=date(2026, 4, 22),
            flight_full_ru="не улетела",
            flight_full_uz="uchmadi",
        )
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ❌ ✈️ 22 апр."
    assert "не улетела" in short


def test_most_recent_close_wins() -> None:
    row = _row(
        period=PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 3, 20)),
        coke=CokeState(),
        analyses=AnalysesState(
            kind=TrackBStageKind.CLOSED_SUCCESS, closed_at=date(2026, 4, 15)
        ),
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ✅ 🧪 15 апр."
    assert short == ""


def test_no_closed_tracks_fallback() -> None:
    row = _row()
    line, short = build_idle_line(row, TODAY)
    assert "💤" in line
    assert short == ""


def test_uz_language() -> None:
    token = _lang_var.set("uz")
    try:
        row = _row(
            period=PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 4, 12)),
            coke=CokeState(),
        )
        line, short = build_idle_line(row, TODAY)
        assert line == "💤 ❌ 🌙 12 apr."
        assert short == ""
    finally:
        _lang_var.reset(token)


# --- S19b §12: idle short text extraction ---


def test_idle_negative_treatment_has_short() -> None:
    row = _row(
        treatment=TreatmentState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 8),
            treatment_end_date=date(2026, 4, 8),
            full_ru="не лечилась",
            full_uz="davolanmadi",
        )
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ❌ 🤒 8 апр."
    assert short == "<blockquote expandable>не лечилась</blockquote>"


def test_idle_negative_treatment_no_short() -> None:
    row = _row(
        treatment=TreatmentState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 8),
            treatment_end_date=date(2026, 4, 8),
        )
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ❌ 🤒 8 апр."
    assert short == ""


def test_idle_negative_other_has_short() -> None:
    row = _row(
        track_c=OtherTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 3, 30),
            description_ru="муж против",
            description_uz="eri qarshi",
        )
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ❌ 🔖 30 мар."
    assert short == "<blockquote expandable>муж против</blockquote>"


def test_idle_success_no_short() -> None:
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.CLOSED_SUCCESS, closed_at=date(2026, 4, 8)
        )
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ✅ 🧪 8 апр."
    assert short == ""


def test_idle_negative_dif_has_short() -> None:
    row = _row(
        track_d=DifTrackState(
            dif_phase="skipped",
            dif_date=date(2026, 4, 22),
            dif_full_ru="Ташкент-Москва",
            dif_full_uz="Toshkent-Moskva",
        )
    )
    line, short = build_idle_line(row, TODAY)
    assert line == "💤 ❌ 💉 22 апр."
    assert short == "<blockquote expandable>Ташкент-Москва</blockquote>"


def test_idle_uz_short() -> None:
    token = _lang_var.set("uz")
    try:
        row = _row(
            track_c=OtherTrackState(
                kind=TrackStateKind.CLOSED_NEGATIVE,
                closed_at=date(2026, 3, 30),
                description_ru="муж против",
                description_uz="eri qarshi",
            )
        )
        line, short = build_idle_line(row, TODAY)
        assert line == "💤 ❌ 🔖 30 mar."
        assert short == "<blockquote expandable>eri qarshi</blockquote>"
    finally:
        _lang_var.reset(token)


class TestIdleLineDoctorIcons:
    """S47: idle_line distinguishes doctor substages with correct icons."""

    def test_doctor_1st_rejection_shows_red_circle(self) -> None:
        row = _row(
            doctor_1st=Doctor1stState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_at=date(2026, 4, 1),
                full_ru="не подходит",
            ),
        )
        line, full_text = build_idle_line(row, TODAY)
        assert "🔴" in line
        assert "🥼" in line
        assert full_text != ""

    def test_doctor_2nd_rejection_shows_double_coat(self) -> None:
        row = _row(
            doctor_2nd=Doctor2ndState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_at=date(2026, 4, 1),
                donor_full_ru="донор не подходит",
            ),
        )
        line, _ = build_idle_line(row, TODAY)
        assert "🔴" in line
        assert "🥼🥼" in line

    def test_treatment_closed_shows_sick_icon(self) -> None:
        row = _row(
            treatment=TreatmentState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_at=date(2026, 4, 1),
                treatment_end_date=date(2026, 3, 20),
                full_ru="не лечилась",
            ),
        )
        line, _ = build_idle_line(row, TODAY)
        assert "🤒" in line
        assert "❌" in line

    def test_analyses_closed_shows_test_tube(self) -> None:
        row = _row(
            analyses=AnalysesState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_at=date(2026, 4, 1),
                full_ru="пропустила",
            ),
        )
        line, _ = build_idle_line(row, TODAY)
        assert "🧪" in line
