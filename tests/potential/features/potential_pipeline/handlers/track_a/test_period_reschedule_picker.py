"""period_reschedule_picker: on_selected calls reschedule + renders sub-period."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

from potential.features.potential_pipeline.handlers.track_a.period_reschedule_picker import (  # noqa: E501
    _make_cancel_to,
    _make_on_selected,
    build_router,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


async def test_on_selected_calls_reschedule() -> None:
    reschedule = AsyncMock()
    reschedule.reschedule_waiting = AsyncMock(return_value=10)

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
        reschedule=reschedule,
        card_fetcher=card_fetcher,
    )
    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    await on_selected(bot, 99, 0, 42, 555, date(2026, 4, 28))

    reschedule.reschedule_waiting.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
        previous_event_id=7,
        new_expected_date=date(2026, 4, 28),
    )


async def test_on_selected_skips_without_active_waiting() -> None:
    reschedule = AsyncMock()
    card = MagicMock()
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    on_selected = _make_on_selected(
        reschedule=reschedule,
        card_fetcher=card_fetcher,
    )
    bot = MagicMock()
    await on_selected(bot, 99, 0, 42, 555, date(2026, 4, 28))

    reschedule.reschedule_waiting.assert_not_awaited()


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


def test_build_router() -> None:
    reschedule = AsyncMock()
    card_fetcher = AsyncMock()
    router = build_router(reschedule=reschedule, card_fetcher=card_fetcher)
    assert router is not None
