"""Tests for flow screen text builder (S21b §1)."""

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
def test_build_flow_screen_text_with_context() -> None:
    card = _mock_card()
    text = build_flow_screen_text(
        card=card,
        context_ru="Перестала пить",
        context_uz="To'xtatdi",
    )
    assert "👩" in text
    assert "Озода Шарипова" in text
    assert "<blockquote expandable>" in text
    assert "Перестала пить" in text


@pytest.mark.usefixtures("_ru")
def test_build_flow_screen_text_empty_context() -> None:
    card = _mock_card()
    text = build_flow_screen_text(card=card, context_ru="", context_uz="")
    assert "👩" in text
    assert "<blockquote" not in text


@pytest.mark.usefixtures("_ru")
def test_build_flow_screen_text_html_escapes_context() -> None:
    card = _mock_card()
    text = build_flow_screen_text(
        card=card,
        context_ru="<script>alert(1)</script>",
        context_uz="",
    )
    assert "&lt;script&gt;" in text
    assert "<script>" not in text


def test_build_flow_screen_text_uz_lang() -> None:
    _lang_var.set("uz")
    card = _mock_card()
    text = build_flow_screen_text(
        card=card,
        context_ru="Перестала пить",
        context_uz="Toxtatdi",
    )
    assert "Toxtatdi" in text
    assert "Перестала пить" not in text


@pytest.mark.usefixtures("_ru")
async def test_make_flow_screen_builder_static_context() -> None:
    card = _mock_card()
    fetcher = AsyncMock(spec=CardFetcher)
    fetcher.fetch_card = AsyncMock(return_value=card)
    container = AsyncMock()
    container.get = AsyncMock(return_value=fetcher)
    builder = make_flow_screen_builder(
        context_ru="Перенос",
        context_uz="Ko'chirish",
    )
    text = await builder(100, 42, container)
    assert "👩" in text
    assert "Перенос" in text
    fetcher.fetch_card.assert_awaited_once_with(contact_id=42, telegram_id=100)


@pytest.mark.usefixtures("_ru")
async def test_make_flow_screen_builder_dynamic_context() -> None:
    card = _mock_card()
    fetcher = AsyncMock(spec=CardFetcher)
    fetcher.fetch_card = AsyncMock(return_value=card)
    container = AsyncMock()
    container.get = AsyncMock(return_value=fetcher)

    def _ctx(c: PotentialCardData) -> tuple[str, str]:
        return ("Динамический", "Dinamik")

    builder = make_flow_screen_builder(context_fn=_ctx)
    text = await builder(100, 42, container)
    assert "Динамический" in text
