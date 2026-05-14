"""Tests for flow screen text builder (S25 — header only, no blockquote)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
    make_flow_screen_builder,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.protocols import CardFetcher


@pytest.fixture()
def _ru() -> None:
    _lang_var.set("ru")


def _mock_card(name: str = "Озода Шарипова") -> PotentialCardData:
    contact = MagicMock()
    contact.name = name
    contact.age = 31
    contact.city = "Кашкадарьинская"
    contact.program_type = "surrogate"
    card = MagicMock(spec=PotentialCardData)
    card.contact = contact
    card.events = []
    card.phones = []
    return card


@pytest.mark.usefixtures("_ru")
def test_build_flow_screen_text_header_only() -> None:
    card = _mock_card()
    text = build_flow_screen_text(card=card)
    assert "👩" in text
    assert "Озода Шарипова" in text
    assert "<blockquote" not in text


@pytest.mark.usefixtures("_ru")
async def test_make_flow_screen_builder_header_only() -> None:
    card = _mock_card()
    fetcher = AsyncMock(spec=CardFetcher)
    fetcher.fetch_card = AsyncMock(return_value=card)
    container = AsyncMock()
    container.get = AsyncMock(return_value=fetcher)
    builder = make_flow_screen_builder()
    text = await builder(100, 42, container)
    assert "👩" in text
    assert "<blockquote" not in text
    fetcher.fetch_card.assert_awaited_once_with(contact_id=42, telegram_id=100)


# ===== Phase S28: Track context on flow screens =====


def _mk_real_card(track_a: PeriodTrackState) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Зулфия",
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


@pytest.fixture(autouse=False)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


@pytest.mark.usefixtures("_lang")
class TestFlowScreenWithPeriodContext:
    def test_period_context_includes_period_line(self) -> None:
        """S28 Bug #3: period flow screen must show period track line."""
        card = _mk_real_card(
            PeriodTrackState(
                kind=TrackStateKind.WAITING_PERIOD,
                expected=date(2026, 5, 14),
            )
        )
        text = build_flow_screen_text(card=card, track_context="period")
        assert "🌙" in text

    def test_no_context_omits_track_line(self) -> None:
        card = _mk_real_card(
            PeriodTrackState(
                kind=TrackStateKind.WAITING_PERIOD,
                expected=date(2026, 5, 14),
            )
        )
        text = build_flow_screen_text(card=card)
        assert "🌙" not in text


@pytest.mark.usefixtures("_lang")
class TestFlowScreenWithCokeContext:
    def test_coke_context_includes_coke_line(self) -> None:
        """S28 Bug #10: coke flow screen must show coke track line."""
        card = _mk_real_card(
            PeriodTrackState(
                kind=TrackStateKind.COKE_ACTIVE,
                coke_start=date(2026, 5, 1),
                coke_day=10,
            )
        )
        text = build_flow_screen_text(card=card, track_context="coke")
        assert "💊" in text
        assert "10/21" in text
