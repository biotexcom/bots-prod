"""period_waiting_picker: enter_period_picker sets FSM + on_selected writes."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (  # noqa: E501
    PeriodWaitingPickerSG,
    _make_cancel_to,
    _make_on_selected,
    enter_period_picker,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


async def _fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    return FSMContext(storage=storage, key=key)


def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    # Make bot async-compatible for edit_message
    cb.bot.edit_message_text = AsyncMock()
    cb.message.message_id = 555
    cb.message.message_thread_id = 0
    return cb


async def test_enter_period_picker_sets_fsm_and_data() -> None:
    cb = _callback()
    state = await _fsm()
    await enter_period_picker(cb, state, contact_id=42)
    assert await state.get_state() == "PeriodWaitingPickerSG:waiting_date"
    data = await state.get_data()
    assert data["contact_id"] == 42
    assert data["entry_msg_id"] == 555


async def test_make_on_selected_calls_saver_and_renders() -> None:
    saver = AsyncMock()
    saver.save_waiting_period = AsyncMock(return_value=7)
    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        waiting_event_id=7,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    on_selected = _make_on_selected(saver=saver, card_fetcher=card_fetcher)
    bot = MagicMock()
    bot.edit_message_text = AsyncMock()

    await on_selected(
        bot,
        99,  # telegram_id
        0,  # thread_id
        42,  # entity_id
        555,  # entry_msg_id
        date(2026, 4, 25),
    )

    saver.save_waiting_period.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
        expected_date=date(2026, 4, 25),
    )
    card_fetcher.fetch_card.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
    )


async def test_make_cancel_to_renders_without_saving() -> None:
    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    cancel_to = _make_cancel_to(card_fetcher=card_fetcher)
    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    await cancel_to(bot, 99, 0, 42, 555)

    card_fetcher.fetch_card.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
    )


def test_sg_has_waiting_date() -> None:
    assert "waiting_date" in {
        s.split(":")[-1] for s in PeriodWaitingPickerSG.__state_names__
    }
