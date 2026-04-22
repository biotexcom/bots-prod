"""period_waiting_picker: create_period_waiting_router + enter_period_picker (S4b)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (  # noqa: E501
    PeriodWaitingPickerSG,
    create_period_waiting_router,
    enter_period_picker,
)


async def _fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    return FSMContext(storage=storage, key=key)


def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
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


def test_create_period_waiting_router_registers_day_select_and_cancel() -> None:
    """S4b: parent router owns day-select + CANCEL via @inject.

    Expected callback handlers on the parent router:
      - on_calendar_step (SimpleCalendarCallback.filter + StateFilter)
      - on_cancel (FlowStepCb.filter(CANCEL) + StateFilter)
    The inner date_picker router adds the entry handler (never-entry filter).
    """
    router = create_period_waiting_router()
    # 2 callback handlers on parent (day-select + CANCEL); inner router has 1.
    assert len(router.callback_query.handlers) == 2
