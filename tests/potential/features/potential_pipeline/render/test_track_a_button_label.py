"""Dynamic Track A button label: 🌙 Месячные ↔ 💊 Коки (§9)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime
from typing import Any

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_card(track_a: PeriodTrackState) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Тест",
            created_at=datetime(2026, 5, 1),
            updated_at=datetime(2026, 5, 1),
        ),
        phones=[],
        events=[],
        track_a=track_a,
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def _track_a_button_text(card: PotentialCardData) -> str:
    kb = build_main_card_keyboard(card)
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data and "period" in btn.callback_data:
                return btn.text
    raise AssertionError("Track A button not found in keyboard")


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        (TrackStateKind.EMPTY, "🌙 Месячные"),
        (TrackStateKind.WAITING_PERIOD, "🌙 Месячные"),
        (TrackStateKind.CLOSED_SUCCESS, "🌙 Месячные"),
        (TrackStateKind.CLOSED_NEGATIVE, "🌙 Месячные"),
        (TrackStateKind.COKE_ACTIVE, "💊 Коки"),
        (TrackStateKind.WAITING_COKE, "💊 Коки"),
    ],
)
def test_track_a_button_label(kind: TrackStateKind, expected: str) -> None:
    extra: dict[str, Any] = {}
    if kind == TrackStateKind.WAITING_PERIOD:
        extra = {"expected": date(2026, 5, 15)}
    if kind == TrackStateKind.COKE_ACTIVE:
        extra = {"coke_start": date(2026, 5, 1), "coke_day": 5}
    if kind in (TrackStateKind.CLOSED_SUCCESS, TrackStateKind.CLOSED_NEGATIVE):
        extra = {"closed_at": date(2026, 4, 20)}
    if kind == TrackStateKind.WAITING_COKE:
        extra = {"period_date": date(2026, 5, 13)}
    card = _mk_card(PeriodTrackState(kind=kind, **extra))
    assert _track_a_button_text(card) == expected


def test_waiting_coke_button_style_primary() -> None:
    """S28 Bug #4: WAITING_COKE button must be primary."""
    card = _mk_card(
        PeriodTrackState(
            kind=TrackStateKind.WAITING_COKE,
            period_date=date(2026, 5, 13),
        )
    )
    kb = build_main_card_keyboard(card)
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data and "period" in btn.callback_data:
                assert btn.style == "primary", (
                    f"WAITING_COKE button style={btn.style}, expected 'primary'"
                )
                break
        else:
            continue
        break
    else:
        raise AssertionError("Track A button not found")


def test_track_a_button_label_uz() -> None:
    token = _lang_var.set("uz")
    try:
        card = _mk_card(
            PeriodTrackState(
                kind=TrackStateKind.COKE_ACTIVE,
                coke_start=date(2026, 5, 1),
                coke_day=5,
            )
        )
        assert _track_a_button_text(card) == "💊 Koklar"
    finally:
        _lang_var.reset(token)
