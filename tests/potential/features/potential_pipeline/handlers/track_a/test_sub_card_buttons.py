"""sub_card_buttons: back handlers + finish_coke (Phase S6-0b: contact_id in cb)."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.handlers.track_a.sub_card_buttons import (
    handle_back_to_main,
    handle_finish_coke,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.bot.edit_message_text = AsyncMock()
    cb.message.message_id = 555
    return cb


async def test_back_fetches_and_renders_card() -> None:
    cb = _callback()
    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    callback_data = PeriodSub(action=PeriodSubAction.WAITING_BACK, contact_id=42)

    await handle_back_to_main(
        cb,
        callback_data,
        card_fetcher=card_fetcher,
        log_event="x",
    )
    card_fetcher.fetch_card.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
    )


async def test_back_uses_callback_data_contact_id_not_fsm() -> None:
    """Regression PM-S6-0b: BACK reads contact_id from callback_data, not FSM."""
    cb = _callback()
    card = MagicMock()
    card.contact = MagicMock(id=777, name="X")
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    # callback_data contact_id is the source of truth (FSM is irrelevant
    # to this handler now -- a previous SAVE may have called state.clear()).
    callback_data = PeriodSub(action=PeriodSubAction.COKE_BACK, contact_id=777)

    await handle_back_to_main(
        cb,
        callback_data,
        card_fetcher=card_fetcher,
        log_event="x",
    )
    card_fetcher.fetch_card.assert_awaited_once_with(
        contact_id=777,
        telegram_id=99,
    )


async def test_finish_coke_calls_service() -> None:
    cb = _callback()
    finisher = AsyncMock()
    finisher.finish_coke = AsyncMock(return_value=30)

    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=21,
        coke_event_id=9,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    callback_data = PeriodSub(action=PeriodSubAction.COKE_FINISH, contact_id=42)

    await handle_finish_coke(
        cb,
        callback_data,
        card_fetcher=card_fetcher,
        finisher=finisher,
    )
    finisher.finish_coke.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
        previous_event_id=9,
    )


async def test_finish_coke_skips_without_active_coke() -> None:
    cb = _callback()
    finisher = AsyncMock()

    card = MagicMock()
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    callback_data = PeriodSub(action=PeriodSubAction.COKE_FINISH, contact_id=42)

    await handle_finish_coke(
        cb,
        callback_data,
        card_fetcher=card_fetcher,
        finisher=finisher,
    )
    finisher.finish_coke.assert_not_awaited()
