"""sub_card_buttons: back handlers + finish_coke."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from potential.features.potential_pipeline.handlers.track_a.sub_card_buttons import (
    handle_back_to_main,
    handle_finish_coke,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


async def _fsm(with_contact: bool = True) -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    fsm = FSMContext(storage=storage, key=key)
    if with_contact:
        await fsm.update_data(contact_id=42)
    return fsm


def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.bot.edit_message_text = AsyncMock()
    cb.message.message_id = 555
    return cb


async def test_back_fetches_and_renders_card() -> None:
    state = await _fsm()
    cb = _callback()
    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    await handle_back_to_main(
        cb,
        state,
        card_fetcher=card_fetcher,
        log_event="x",
    )
    card_fetcher.fetch_card.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
    )


async def test_back_skips_without_contact_id() -> None:
    state = await _fsm(with_contact=False)
    cb = _callback()
    card_fetcher = AsyncMock()

    await handle_back_to_main(
        cb,
        state,
        card_fetcher=card_fetcher,
        log_event="x",
    )
    card_fetcher.fetch_card.assert_not_awaited()


async def test_finish_coke_calls_service() -> None:
    state = await _fsm()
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

    await handle_finish_coke(
        cb,
        state,
        card_fetcher=card_fetcher,
        finisher=finisher,
    )
    finisher.finish_coke.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
        previous_event_id=9,
    )


async def test_finish_coke_skips_without_active_coke() -> None:
    state = await _fsm()
    cb = _callback()
    finisher = AsyncMock()

    card = MagicMock()
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    await handle_finish_coke(
        cb,
        state,
        card_fetcher=card_fetcher,
        finisher=finisher,
    )
    finisher.finish_coke.assert_not_awaited()


async def test_finish_coke_skips_without_contact_id() -> None:
    state = await _fsm(with_contact=False)
    cb = _callback()
    finisher = AsyncMock()
    card_fetcher = AsyncMock()

    await handle_finish_coke(
        cb,
        state,
        card_fetcher=card_fetcher,
        finisher=finisher,
    )
    finisher.finish_coke.assert_not_awaited()
    card_fetcher.fetch_card.assert_not_awaited()
