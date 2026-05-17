"""S31: Track A button is always 🌙💊 (unified submenu entry)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_card(period: PeriodState, coke: CokeState | None = None) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Тест",
            created_at=datetime(2026, 5, 1),
            updated_at=datetime(2026, 5, 1),
        ),
        phones=[],
        events=[],
        period=period,
        coke=coke or CokeState(),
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
    ("period", "coke"),
    [
        (PeriodState(), CokeState()),
        (PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 15)), CokeState()),
        (
            PeriodState(kind=PeriodKind.STARTED),
            CokeState(kind=CokeKind.FINISHED, closed_at=date(2026, 4, 20)),
        ),
        (
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 4, 20)),
            CokeState(),
        ),
        (
            PeriodState(kind=PeriodKind.STARTED),
            CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=date(2026, 5, 1),
                coke_day=5,
            ),
        ),
        (PeriodState(kind=PeriodKind.STARTED), CokeState()),
    ],
)
def test_track_a_button_label_always_moon_pill(
    period: PeriodState, coke: CokeState
) -> None:
    card = _mk_card(period, coke)
    assert _track_a_button_text(card) == "🌙💊"


def test_started_empty_button_style_primary() -> None:
    """STARTED+EMPTY → button primary (not active)."""
    card = _mk_card(
        PeriodState(
            kind=PeriodKind.STARTED,
            period_date=date(2026, 5, 13),
        )
    )
    kb = build_main_card_keyboard(card)
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data and "period" in btn.callback_data:
                assert btn.style == "primary", (
                    f"STARTED+EMPTY button style={btn.style}, expected 'primary'"
                )
                return
    raise AssertionError("Track A button not found")
