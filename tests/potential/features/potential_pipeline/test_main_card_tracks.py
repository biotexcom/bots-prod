"""Main-card Mode 1 renders track lines in chronological order (S20a)."""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

from potential.features.potential_pipeline.render.main_card import build_main_card_text
from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from potential.models.period_enums import PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.models.treatment_state import TreatmentState


def _card(
    *,
    mode: CardMode,
    period: PeriodState,
    coke: CokeState,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState | None = None,
    analyses: AnalysesState | None = None,
    treatment: TreatmentState | None = None,
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
) -> MagicMock:
    card = MagicMock()
    card.mode = mode
    card.period = period
    card.coke = coke
    card.track_b = track_b
    card.track_c = (
        track_c if track_c is not None else OtherTrackState(kind=TrackStateKind.EMPTY)
    )
    card.analyses = analyses if analyses is not None else AnalysesState()
    card.treatment = treatment if treatment is not None else TreatmentState()
    card.doctor_1st = doctor_1st if doctor_1st is not None else Doctor1stState()
    card.doctor_2nd = doctor_2nd if doctor_2nd is not None else Doctor2ndState()
    card.track_d = DifTrackState()
    card.final = None
    card.events = []
    card.contact = MagicMock()
    card.contact.id = 42
    card.contact.name = "Test"
    card.contact.age = None
    card.contact.city = None
    card.contact.height = None
    card.contact.weight = None
    card.contact.blood_type = None
    card.contact.children_count = None
    card.contact.cesarean_count = None
    card.contact.program_type = None
    card.phones = []
    return card


def test_mode_normal_renders_both_tracks_a_and_b() -> None:
    card = _card(
        mode=CardMode.NORMAL,
        period=PeriodState(
            kind=PeriodKind.WAITING, expected=date(2026, 4, 25), waiting_event_id=7
        ),
        coke=CokeState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            substage="appointment",
            appointment_date=date(2026, 4, 22),
            appointment_event_id=10,
        ),
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 4, 22),
        ),
    )
    text = build_main_card_text(card)
    assert "🌙" in text
    assert "🧪" in text


def test_mode_normal_track_a_active_track_b_empty() -> None:
    card = _card(
        mode=CardMode.NORMAL,
        period=PeriodState(
            kind=PeriodKind.WAITING, expected=date(2026, 4, 25), waiting_event_id=7
        ),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
    )
    text = build_main_card_text(card)
    assert "🌙" in text
    assert "🧪" not in text


def test_mode_normal_track_a_empty_track_b_active() -> None:
    card = _card(
        mode=CardMode.NORMAL,
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            substage="appointment",
            appointment_date=date(2026, 4, 22),
            appointment_event_id=10,
        ),
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 4, 22),
        ),
    )
    text = build_main_card_text(card)
    assert "🌙" not in text
    assert "🧪" in text


def test_track_a_and_c_render_in_parallel() -> None:
    card = _card(
        mode=CardMode.OTHER_ACTIVE,
        period=PeriodState(
            kind=PeriodKind.WAITING, expected=date(2026, 4, 25), waiting_event_id=7
        ),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            end_date=date(2026, 5, 10),
            other_event_id=22,
        ),
    )
    text = build_main_card_text(card)
    assert "🌙" in text
    assert "🔖" in text


def test_track_c_active_only_renders_c_line_no_banner() -> None:
    card = _card(
        mode=CardMode.OTHER_ACTIVE,
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            end_date=date(2026, 5, 10),
            other_event_id=22,
        ),
    )
    text = build_main_card_text(card)
    assert "🔖" in text
    assert "💭" not in text
