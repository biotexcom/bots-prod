"""Tests for flow screen text builder (S25 — header only, no blockquote)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
    make_flow_screen_builder,
)
from potential.models.card_data import PotentialCardData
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
