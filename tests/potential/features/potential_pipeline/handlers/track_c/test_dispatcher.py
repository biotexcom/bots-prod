"""handle_other_entry routes by track_c.kind (parametrized)."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from potential.features.potential_pipeline.handlers.track_c.dispatcher import (
    handle_other_entry,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import OtherTrackState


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
        (TrackStateKind.OTHER_ACTIVE, "render_sub"),
    ],
)
async def test_dispatch_by_track_c_kind(
    kind: TrackStateKind,
    target: str,
) -> None:
    cb = _callback()
    state = await _fsm()
    await state.update_data(contact_id=42)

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
    render_sub_other = AsyncMock()

    await handle_other_entry(
        cb,
        state,
        card_fetcher=card_fetcher,
        enter_other_flow=enter_other_flow,
        render_sub_other=render_sub_other,
    )

    if target == "enter_picker":
        enter_other_flow.assert_awaited_once()
        # signature: (callback, state, contact_id)
        args = enter_other_flow.await_args
        assert args is not None
        assert args.args[2] == 42
    else:
        enter_other_flow.assert_not_awaited()

    if target == "render_sub":
        render_sub_other.assert_awaited_once()
    else:
        render_sub_other.assert_not_awaited()


async def test_dispatch_no_contact_id_warns_and_returns() -> None:
    cb = _callback()
    state = await _fsm()
    # No contact_id in FSM data.

    card_fetcher = AsyncMock()
    enter_other_flow = AsyncMock()

    await handle_other_entry(
        cb,
        state,
        card_fetcher=card_fetcher,
        enter_other_flow=enter_other_flow,
    )

    card_fetcher.fetch_card.assert_not_called()
    enter_other_flow.assert_not_called()


async def test_dispatch_unknown_kind_logs_warning() -> None:
    """Defensive: track_c.kind not in any of the documented states."""
    cb = _callback()
    state = await _fsm()
    await state.update_data(contact_id=42)

    # Use an unrelated kind to simulate "unknown" branch.
    track_c = OtherTrackState(kind=TrackStateKind.WAITING_PERIOD)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_c))

    enter_other_flow = AsyncMock()
    render_sub_other = AsyncMock()

    await handle_other_entry(
        cb,
        state,
        card_fetcher=card_fetcher,
        enter_other_flow=enter_other_flow,
        render_sub_other=render_sub_other,
    )

    enter_other_flow.assert_not_awaited()
    render_sub_other.assert_not_awaited()


async def test_dispatch_contact_deleted_race_returns_silently() -> None:
    """TG-1: ContactNotFoundError inside TaskGroup -> safe_fetch_card returns
    None -> dispatcher logs + returns without invoking any render branch.
    """
    from call_bot.errors import ContactNotFoundError

    cb = _callback()
    state = await _fsm()
    await state.update_data(contact_id=42)

    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(
        side_effect=ExceptionGroup("tg", [ContactNotFoundError(contact_id=42)]),
    )
    enter_other_flow = AsyncMock()
    render_sub_other = AsyncMock()

    await handle_other_entry(
        cb,
        state,
        card_fetcher=card_fetcher,
        enter_other_flow=enter_other_flow,
        render_sub_other=render_sub_other,
    )

    enter_other_flow.assert_not_awaited()
    render_sub_other.assert_not_awaited()
