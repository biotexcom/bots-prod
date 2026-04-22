"""coke_stop_flow on_save + cancel_to."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

from libs.flows.text_input_llm import SaveContext
from potential.features.potential_pipeline.handlers.track_a.coke_stop_flow import (
    _make_cancel_to,
    _make_on_save_with_bot,
    build_router,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


async def test_on_save_calls_stopper() -> None:
    stopper = AsyncMock()
    stopper.stop_coke = AsyncMock(return_value=14)

    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=5,
        coke_event_id=9,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    bot = MagicMock()
    bot.edit_message_text = AsyncMock()

    on_save = _make_on_save_with_bot(
        bot=bot,
        stopper=stopper,
        card_fetcher=card_fetcher,
    )
    ctx = SaveContext(
        telegram_id=99,
        entity_id=42,
        thread_id=0,
        entry_msg_id=555,
        reason_ru="побочки",
        reason_uz="yon ta'sirlar",
        original_lang="ru",
        normalized_by_llm=True,
    )
    await on_save(ctx)

    stopper.stop_coke.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
        previous_event_id=9,
        reason_ru="побочки",
        reason_uz="yon ta'sirlar",
        original_lang="ru",
        normalized_by_llm=True,
    )


async def test_on_save_skips_without_active_coke() -> None:
    stopper = AsyncMock()
    card = MagicMock()
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    bot = MagicMock()
    on_save = _make_on_save_with_bot(
        bot=bot,
        stopper=stopper,
        card_fetcher=card_fetcher,
    )
    ctx = SaveContext(
        telegram_id=99,
        entity_id=42,
        thread_id=0,
        entry_msg_id=555,
        reason_ru="x",
        reason_uz="x",
        original_lang="ru",
        normalized_by_llm=True,
    )
    await on_save(ctx)
    stopper.stop_coke.assert_not_awaited()


async def test_cancel_to_renders_sub_coke() -> None:
    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=5,
        coke_event_id=9,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    cancel_to = _make_cancel_to(card_fetcher=card_fetcher)
    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    await cancel_to(bot, 99, 0, 42, 555)
    card_fetcher.fetch_card.assert_awaited_once()


def test_build_router() -> None:
    bot = MagicMock()
    stopper = AsyncMock()
    card_fetcher = AsyncMock()
    llm = AsyncMock()
    router = build_router(
        bot=bot,
        stopper=stopper,
        card_fetcher=card_fetcher,
        llm=llm,
    )
    assert router is not None
