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
    track_c: OtherTrackState | None = None,
) -> MagicMock:
    card = MagicMock()
    card.mode = mode
    card.track_a = track_a
    card.track_b = track_b
    card.track_c = track_c if track_c is not None else OtherTrackState()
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
    """S14 §7.6 + Rule 10 — both tracks in Y-format."""
    card = _card(
        mode=CardMode.NORMAL,
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=date(2026, 4, 25),
            waiting_event_id=7,
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            substage="appointment",
            appointment_date=date(2026, 4, 22),
            appointment_event_id=10,
            is_retake=False,
        ),
    )
    text = build_main_card_text(card)
    assert "🌙 <b>Месячные</b>" in text
    assert "🧪 <b>Анализы</b>" in text
    a_idx = text.index("🌙 <b>Месячные</b>")
    b_idx = text.index("🧪 <b>Анализы</b>")
    assert a_idx < b_idx


def test_mode_normal_track_a_active_track_b_empty() -> None:
    """S14 Rule 10 — empty Track B renders nothing (no placeholder line)."""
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
    assert "🌙 <b>Месячные</b>" in text
    assert "Анализы — не назначено" not in text


def test_mode_normal_track_a_empty_track_b_active() -> None:
    """S14 §7.5 — empty Track A renders nothing (no placeholder line)."""
    card = _card(
        mode=CardMode.NORMAL,
        track_a=PeriodTrackState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            substage="appointment",
            appointment_date=date(2026, 4, 22),
            appointment_event_id=10,
            is_retake=False,
        ),
    )
    text = build_main_card_text(card)
    assert "Цикл/Коки — не назначено" not in text
    assert "🧪 <b>Анализы</b> 22 апреля" in text


def test_track_a_and_c_render_in_parallel() -> None:
    """S14 §7.7 Rule 9 — Track C is a parallel track-line, NOT a banner.

    Even when ``card.mode == OTHER_ACTIVE`` (the value compute_card_mode emits
    today when track_c is non-empty), Track A and Track C must render side by
    side as Y-format lines. The legacy ``mode_other_active_banner`` body that
    suppressed A/B is gone — Track C now coexists with A/B.
    """
    card = _card(
        mode=CardMode.OTHER_ACTIVE,
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=date(2026, 4, 25),
            waiting_event_id=7,
        ),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            description_ru="кредит",
            description_uz="kredit",
            end_date=date(2026, 5, 10),
            other_event_id=22,
        ),
    )
    text = build_main_card_text(card)
    assert "🌙 <b>Месячные</b>" in text
    assert "🔖 <b>Другое</b>" in text
    a_idx = text.index("🌙 <b>Месячные</b>")
    c_idx = text.index("🔖 <b>Другое</b>")
    assert a_idx < c_idx
    # Legacy banner format must not leak through.
    assert "💭 кредит до" not in text
    assert "срок прошёл" not in text


def test_track_c_active_only_renders_c_line_no_banner() -> None:
    """S14 §7.7 Rule 9 — when ONLY Track C is active, render the C line alone.

    No legacy ``💭 description до DD.MM.YYYY`` banner; the new Y-format
    ``🔖 <b>Другое</b> {DD месяц}\\n«short»`` is the sole body content.
    """
    card = _card(
        mode=CardMode.OTHER_ACTIVE,
        track_a=PeriodTrackState(),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            description_ru="муж против",
            description_uz="er qarshi",
            end_date=date(2026, 5, 10),
            other_event_id=22,
        ),
    )
    text = build_main_card_text(card)
    assert "🔖 <b>Другое</b>" in text
    assert "«муж против»" in text
    assert "💭 муж против до" not in text
