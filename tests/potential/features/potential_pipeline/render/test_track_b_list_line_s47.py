"""S47 — track_b_list_line returns TrackLine | None with new priority order."""

from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.track_b_list_line import (
    build_track_b_list_line,
)
from potential.features.potential_pipeline.render.track_line import TrackLine
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState

TODAY = date(2026, 5, 22)


def test_treatment_returns_trackline_with_full_text() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 6, 1),
        full_ru="антибиотики до конца мая",
        full_uz="may oxirigacha antibiotiklar",
    )
    result = build_track_b_list_line(state, TODAY)
    assert isinstance(result, TrackLine)
    assert "🤒" in result.text
    assert result.full_ru == "антибиотики до конца мая"


def test_doctor_1st_returns_trackline() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="doctor_1st_waiting",
        doctor_1st_date=date(2026, 6, 1),
    )
    result = build_track_b_list_line(state, TODAY)
    assert isinstance(result, TrackLine)
    assert "🥼" in result.text
    assert result.full_ru == ""


def test_analyses_with_extension_has_full_text() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="appointment",
        appointment_date=date(2026, 6, 1),
        extension_count=1,
        full_ru="перенос из-за болезни",
        full_uz="kasallik tufayli ko'chirildi",
    )
    result = build_track_b_list_line(state, TODAY)
    assert isinstance(result, TrackLine)
    assert "🧪" in result.text
    assert result.full_ru == "перенос из-за болезни"


def test_analyses_without_extension_has_no_full_text() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="appointment",
        appointment_date=date(2026, 6, 1),
        extension_count=0,
        full_ru="текст",
    )
    result = build_track_b_list_line(state, TODAY)
    assert isinstance(result, TrackLine)
    assert result.full_ru == ""


def test_donor_verdict_returns_trackline() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.WAITING_DONOR_VERDICT,
        donor_verdict_at=date(2026, 6, 1),
        donor_full_ru="ожидание донора",
        donor_full_uz="donor kutish",
    )
    result = build_track_b_list_line(state, TODAY)
    assert isinstance(result, TrackLine)
    assert "🥼🥼" in result.text
    assert result.full_ru == "ожидание донора"


def test_empty_returns_none() -> None:
    state = AnalysisTrackState(kind=TrackStateKind.EMPTY)
    assert build_track_b_list_line(state, TODAY) is None
