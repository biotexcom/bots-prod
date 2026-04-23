"""Main-card Mode 1 renders BOTH Track A and Track B lines (Phase S5)."""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

from potential.features.potential_pipeline.render.main_card import build_main_card_text
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


def _card(
    *,
    mode: CardMode,
    track_a: PeriodTrackState,
    track_b: AnalysisTrackState,
) -> MagicMock:
    card = MagicMock()
    card.mode = mode
    card.track_a = track_a
    card.track_b = track_b
    card.track_c = OtherTrackState()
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
    card.phones = []
    return card


def test_mode_normal_renders_both_tracks_a_and_b() -> None:
    card = _card(
        mode=CardMode.NORMAL,
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=date(2026, 4, 25),
            waiting_event_id=7,
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=date(2026, 4, 22),
            appointment_event_id=10,
            is_retake=False,
        ),
    )
    text = build_main_card_text(card)
    # Track A line first, Track B line second (main-card.md "Нижний блок").
    assert "Ждём месячные до 25.04.2026" in text
    assert "Придёт на анализы 22.04.2026" in text
    a_idx = text.index("Ждём месячные")
    b_idx = text.index("Придёт на анализы")
    assert a_idx < b_idx


def test_mode_normal_track_a_active_track_b_empty() -> None:
    card = _card(
        mode=CardMode.NORMAL,
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=date(2026, 4, 25),
            waiting_event_id=7,
        ),
        track_b=AnalysisTrackState(),
    )
    text = build_main_card_text(card)
    assert "Ждём месячные" in text
    assert "Анализы — не назначено" in text


def test_mode_normal_track_a_empty_track_b_active() -> None:
    card = _card(
        mode=CardMode.NORMAL,
        track_a=PeriodTrackState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=date(2026, 4, 22),
            appointment_event_id=10,
            is_retake=False,
        ),
    )
    text = build_main_card_text(card)
    assert "Цикл/Коки — не назначено" in text
    assert "Придёт на анализы 22.04.2026" in text
