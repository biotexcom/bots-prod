"""coke_start_picker: on_selected runs complete_and_schedule + renders."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

from potential.features.potential_pipeline.handlers.track_a.coke_start_picker import (
    _make_cancel_to,
    _make_on_selected,
    build_router,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


async def test_on_selected_calls_transition_when_waiting_active() -> None:
    transition = AsyncMock()
    transition.start_coke_from_waiting = AsyncMock(return_value=(8, 9))

    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        waiting_event_id=7,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    on_selected = _make_on_selected(
        transition=transition,
        card_fetcher=card_fetcher,
    )
    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    await on_selected(bot, 99, 0, 42, 555, date(2026, 4, 25))

    transition.start_coke_from_waiting.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
        previous_waiting_event_id=7,
        start_date=date(2026, 4, 25),
    )
    # fetch_card called twice: before save + after for re-render.
    assert card_fetcher.fetch_card.await_count == 2


async def test_on_selected_skips_when_no_active_waiting() -> None:
    transition = AsyncMock()
    card = MagicMock()
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    on_selected = _make_on_selected(
        transition=transition,
        card_fetcher=card_fetcher,
    )
    bot = MagicMock()
    await on_selected(bot, 99, 0, 42, 555, date(2026, 4, 25))

    transition.start_coke_from_waiting.assert_not_awaited()


async def test_cancel_to_renders_sub_period() -> None:
    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        waiting_event_id=7,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    cancel_to = _make_cancel_to(card_fetcher=card_fetcher)
    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    await cancel_to(bot, 99, 0, 42, 555)

    card_fetcher.fetch_card.assert_awaited_once()


def test_build_router_runs() -> None:
    transition = AsyncMock()
    card_fetcher = AsyncMock()
    router = build_router(transition=transition, card_fetcher=card_fetcher)
    assert router is not None
