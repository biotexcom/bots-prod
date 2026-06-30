"""Doctor 2nd entry picker — structure + guard + track_context tests."""

from __future__ import annotations

from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from apps.potential.features.potential_pipeline.handlers.track_b.doctor_2nd_entry_picker import (  # noqa: E501
    Doctor2ndEntryPickerSG,
    create_doctor_2nd_entry_picker_router,
    enter_doctor_2nd_picker,
)
from apps.potential.models.enums import TrackBStageKind

_MODULE = "apps.potential.features.potential_pipeline.handlers.track_b.doctor_2nd_entry_picker"  # noqa: E501


def _card(doctor_2nd_kind: TrackBStageKind = TrackBStageKind.EMPTY) -> MagicMock:
    card = MagicMock()
    card.contact.id = 42
    card.doctor_2nd.kind = doctor_2nd_kind
    return card


def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.message.message_id = 555
    cb.message.message_thread_id = 0
    return cb


async def _fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    ctx = FSMContext(storage=storage, key=key)
    await ctx.update_data(contact_id=42, entry_msg_id=555, entry_thread_id=0)
    return ctx


def test_sg_has_waiting_date() -> None:
    assert hasattr(Doctor2ndEntryPickerSG, "waiting_date")


def test_router_name() -> None:
    router = create_doctor_2nd_entry_picker_router()
    assert router.name == "doctor_2nd_entry_picker"


@pytest.mark.parametrize(
    "kind,should_save",
    [
        (TrackBStageKind.EMPTY, True),
        (TrackBStageKind.ACTIVE, False),
        (TrackBStageKind.CLOSED_SUCCESS, True),
        (TrackBStageKind.CLOSED_NEGATIVE, True),
    ],
    ids=["empty_saves", "active_blocked", "closed_success_saves", "closed_neg_saves"],
)
@patch(f"{_MODULE}.fire_and_forget_card_render")
@patch(f"{_MODULE}.build_calendar")
async def test_doctor_2nd_guard(
    mock_build_cal: MagicMock,
    mock_render: MagicMock,
    kind: TrackBStageKind,
    should_save: bool,
) -> None:
    mock_cal = MagicMock()
    mock_cal.process_selection = AsyncMock(
        return_value=(True, datetime(2026, 6, 15)),
    )
    mock_build_cal.return_value = mock_cal

    card = _card(doctor_2nd_kind=kind)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    scheduler = AsyncMock()

    router = create_doctor_2nd_entry_picker_router()
    injected = router.callback_query.handlers[0].callback
    handler = injected.__dishka_orig_func__  # type: ignore[attr-defined]

    cb = MagicMock()
    cb.from_user.id = 99

    await handler(
        cb=cb,
        callback_data=MagicMock(),
        state=await _fsm(),
        scheduler=scheduler,
        card_fetcher=card_fetcher,
        bot=MagicMock(),
        settings=MagicMock(),
    )

    if should_save:
        scheduler.save_doctor_2nd_appointment.assert_called_once_with(
            contact_id=42,
            telegram_id=99,
            scheduled_date=date(2026, 6, 15),
        )
    else:
        scheduler.save_doctor_2nd_appointment.assert_not_called()


@patch(f"{_MODULE}.edit_message", new_callable=AsyncMock)
@patch(f"{_MODULE}.build_flow_screen_text")
async def test_enter_doctor_2nd_picker_passes_track_context(
    mock_build_text: MagicMock,
    mock_edit: AsyncMock,
) -> None:
    mock_build_text.return_value = "header"
    cb = _callback()
    state = await _fsm()
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = _card()
    await enter_doctor_2nd_picker(cb, state, contact_id=42, card_fetcher=card_fetcher)
    mock_build_text.assert_called_once()
    _, kwargs = mock_build_text.call_args
    assert kwargs["track_context"] == "doctor_2nd"
