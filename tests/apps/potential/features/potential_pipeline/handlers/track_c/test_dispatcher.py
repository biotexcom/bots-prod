"""handle_other_entry routes by track_c.kind (parametrized)."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from apps.potential.features.potential_pipeline.handlers.track_c.dispatcher import (
    handle_other_entry,
)
from apps.potential.models.enums import TrackStateKind
from apps.potential.models.track_state import OtherTrackState

_FF_PREFIX = "apps.potential.features.potential_pipeline.handlers.track_c.dispatcher"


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


def _card(track_c: OtherTrackState) -> MagicMock:
    card = MagicMock()
    card.contact = MagicMock(id=42, name="Тестовая")
    card.track_c = track_c
    return card


@pytest.mark.parametrize(
    ("kind", "target"),
    [
        (TrackStateKind.EMPTY, "enter_picker"),
        (TrackStateKind.CLOSED_SUCCESS, "enter_picker"),
        (TrackStateKind.CLOSED_NEGATIVE, "enter_picker"),
        (TrackStateKind.OTHER_ACTIVE, "ff_other"),
    ],
)
async def test_dispatch_by_track_c_kind(
    kind: TrackStateKind,
    target: str,
) -> None:
    cb = _callback()
    state = await _fsm()

    if kind == TrackStateKind.OTHER_ACTIVE:
        track_c = OtherTrackState(
            kind=kind,
            description_ru="X",
            description_uz="X",
            end_date=date(2026, 5, 1),
            other_event_id=7,
        )
    else:
        track_c = OtherTrackState(kind=kind)

    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_c))

    enter_other_flow = AsyncMock()

    with patch(f"{_FF_PREFIX}.fire_and_forget_sub_other_render") as ff_other:
        await handle_other_entry(
            cb,
            state,
            contact_id=42,
            card_fetcher=card_fetcher,
            enter_other_flow=enter_other_flow,
        )

        if target == "enter_picker":
            enter_other_flow.assert_awaited_once()
            args = enter_other_flow.await_args
            assert args is not None
            assert args.args[2] == 42
            ff_other.assert_not_called()
        else:
            enter_other_flow.assert_not_awaited()
            ff_other.assert_called_once()


async def test_dispatch_unknown_kind_logs_warning() -> None:
    cb = _callback()
    state = await _fsm()

    track_c = OtherTrackState(kind=TrackStateKind.ANALYSIS_ACTIVE)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_c))

    enter_other_flow = AsyncMock()

    with patch(f"{_FF_PREFIX}.fire_and_forget_sub_other_render") as ff_other:
        await handle_other_entry(
            cb,
            state,
            contact_id=42,
            card_fetcher=card_fetcher,
            enter_other_flow=enter_other_flow,
        )

        enter_other_flow.assert_not_awaited()
        ff_other.assert_not_called()


async def test_dispatch_contact_deleted_race_returns_silently() -> None:
    from apps.call_bot.errors import ContactNotFoundError

    cb = _callback()
    state = await _fsm()

    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(
        side_effect=ExceptionGroup("tg", [ContactNotFoundError(contact_id=42)]),
    )
    enter_other_flow = AsyncMock()

    with patch(f"{_FF_PREFIX}.fire_and_forget_sub_other_render") as ff_other:
        await handle_other_entry(
            cb,
            state,
            contact_id=42,
            card_fetcher=card_fetcher,
            enter_other_flow=enter_other_flow,
        )

        enter_other_flow.assert_not_awaited()
        ff_other.assert_not_called()
