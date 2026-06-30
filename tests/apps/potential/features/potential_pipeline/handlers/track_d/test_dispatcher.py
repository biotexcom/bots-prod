"""handle_dif_entry routes by dif_phase (parametrized)."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from apps.potential.features.potential_pipeline.handlers.track_d.dispatcher import (
    handle_dif_entry,
)
from apps.potential.models.track_state import DifTrackState

_SAFE_FETCH = "apps.potential.services.safe_fetch.safe_fetch_card"
_PREFIX = "apps.potential.features.potential_pipeline.handlers.track_d.dispatcher"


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


def _card(track_d: DifTrackState) -> MagicMock:
    card = MagicMock()
    card.contact = MagicMock(id=42, name="Тестовая")
    card.track_d = track_d
    return card


@pytest.mark.parametrize(
    ("dif_phase", "target"),
    [
        (None, "enter_picker"),
        ("injected", "enter_picker"),
        ("skipped", "enter_picker"),
        ("rescheduled", "ff_dif"),
    ],
)
async def test_dispatch_by_dif_phase(
    dif_phase: str | None,
    target: str,
) -> None:
    cb = _callback()
    state = await _fsm()

    if dif_phase == "rescheduled":
        track_d = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 20))
    elif dif_phase == "injected":
        track_d = DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 10))
    elif dif_phase == "skipped":
        track_d = DifTrackState(dif_phase="skipped", dif_date=date(2026, 5, 10))
    else:
        track_d = DifTrackState()

    card = _card(track_d)
    card_fetcher = AsyncMock()

    with (
        patch(_SAFE_FETCH, return_value=card) as mock_fetch,
        patch(
            "apps.potential.features.potential_pipeline.handlers.track_d"
            ".dif_entry_picker.enter_dif_entry_picker",
            new_callable=AsyncMock,
        ) as picker,
        patch(f"{_PREFIX}.fire_and_forget_sub_dif_render") as ff_dif,
    ):
        await handle_dif_entry(
            cb,
            state,
            contact_id=42,
            card_fetcher=card_fetcher,
        )

        mock_fetch.assert_awaited_once()
        if target == "enter_picker":
            picker.assert_awaited_once()
            ff_dif.assert_not_called()
        else:
            picker.assert_not_awaited()
            ff_dif.assert_called_once()


async def test_dispatch_contact_deleted_race_returns_silently() -> None:
    cb = _callback()
    state = await _fsm()
    card_fetcher = AsyncMock()

    with (
        patch(_SAFE_FETCH, return_value=None),
        patch(
            "apps.potential.features.potential_pipeline.handlers.track_d"
            ".dif_entry_picker.enter_dif_entry_picker",
            new_callable=AsyncMock,
        ) as picker,
        patch(f"{_PREFIX}.fire_and_forget_sub_dif_render") as ff_dif,
    ):
        await handle_dif_entry(
            cb,
            state,
            contact_id=42,
            card_fetcher=card_fetcher,
        )

        picker.assert_not_awaited()
        ff_dif.assert_not_called()
