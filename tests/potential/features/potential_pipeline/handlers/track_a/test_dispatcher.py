"""handle_period_entry routes by track_a.kind (parametrized)."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from potential.features.potential_pipeline.handlers.track_a.dispatcher import (
    handle_period_entry,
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
    cb.message.message_id = 555
    cb.message.message_thread_id = 0
    return cb


def _card(track_a: PeriodTrackState) -> MagicMock:
    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = track_a
    return card


@pytest.mark.parametrize(
    ("kind", "target"),
    [
        (TrackStateKind.EMPTY, "enter_picker"),
        (TrackStateKind.CLOSED_SUCCESS, "enter_picker"),
        (TrackStateKind.CLOSED_NEGATIVE, "enter_picker"),
        (TrackStateKind.WAITING_PERIOD, "ff_period"),
        (TrackStateKind.WAITING_COKE, "enter_coke"),
        (TrackStateKind.COKE_ACTIVE, "ff_coke"),
    ],
)
async def test_dispatch_by_track_a_kind(
    kind: TrackStateKind,
    target: str,
) -> None:
    cb = _callback()
    state = await _fsm()

    if kind == TrackStateKind.WAITING_PERIOD:
        track_a = PeriodTrackState(kind=kind, expected=date(2026, 4, 25))
    elif kind == TrackStateKind.WAITING_COKE:
        track_a = PeriodTrackState(kind=kind, period_date=date(2026, 4, 25))
    elif kind == TrackStateKind.COKE_ACTIVE:
        track_a = PeriodTrackState(
            kind=kind,
            coke_start=date(2026, 4, 25),
            coke_day=7,
        )
    else:
        track_a = PeriodTrackState(kind=kind)

    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_a))
    enter_picker = AsyncMock()
    enter_coke = AsyncMock()

    with (
        patch(
            "potential.features.potential_pipeline.handlers.track_a.dispatcher.fire_and_forget_sub_period_render",
        ) as ff_period,
        patch(
            "potential.features.potential_pipeline.handlers.track_a.dispatcher.fire_and_forget_sub_coke_render",
        ) as ff_coke,
    ):
        await handle_period_entry(
            cb,
            state,
            contact_id=42,
            card_fetcher=card_fetcher,
            enter_period_picker=enter_picker,
            enter_coke_picker=enter_coke,
        )

        if target == "enter_picker":
            enter_picker.assert_awaited_once()
            ff_period.assert_not_called()
            ff_coke.assert_not_called()
            enter_coke.assert_not_awaited()
        elif target == "ff_period":
            enter_picker.assert_not_awaited()
            ff_period.assert_called_once()
            ff_coke.assert_not_called()
            enter_coke.assert_not_awaited()
        elif target == "enter_coke":
            enter_picker.assert_not_awaited()
            ff_period.assert_not_called()
            ff_coke.assert_not_called()
            enter_coke.assert_awaited_once()
        else:
            enter_picker.assert_not_awaited()
            ff_period.assert_not_called()
            ff_coke.assert_called_once()
            enter_coke.assert_not_awaited()


async def test_dispatch_contact_deleted_race_returns_silently() -> None:
    from call_bot.errors import ContactNotFoundError

    cb = _callback()
    state = await _fsm()

    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(
        side_effect=ExceptionGroup("tg", [ContactNotFoundError(contact_id=42)]),
    )
    enter_picker = AsyncMock()
    enter_coke = AsyncMock()

    with (
        patch(
            "potential.features.potential_pipeline.handlers.track_a.dispatcher.fire_and_forget_sub_period_render",
        ) as ff_period,
        patch(
            "potential.features.potential_pipeline.handlers.track_a.dispatcher.fire_and_forget_sub_coke_render",
        ) as ff_coke,
    ):
        await handle_period_entry(
            cb,
            state,
            contact_id=42,
            card_fetcher=card_fetcher,
            enter_period_picker=enter_picker,
            enter_coke_picker=enter_coke,
        )

        enter_picker.assert_not_awaited()
        ff_period.assert_not_called()
        ff_coke.assert_not_called()
        enter_coke.assert_not_awaited()
