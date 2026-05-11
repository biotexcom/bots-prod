"""DatePickerFlow — FSM entry only (S4b contract).

Day-select + CANCEL moved to consumer @inject handlers. Full FSM cycle is
tested via the Track A consumer tests in
`tests/potential/features/potential_pipeline/handlers/track_a/`.
"""

from __future__ import annotations

import pytest
from aiogram import Dispatcher
from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import CallbackQuery, User

from libs.flows import (
    DatePickerConfig,
    build_calendar,
    build_date_context,
    create_date_picker_router,
)
from libs.telegram.calendar import StyledCalendar


class _PickerStates(StatesGroup):
    waiting_date = State()


class _EntryFilter(Filter):
    async def __call__(self, cb: CallbackQuery) -> bool:
        return (cb.data or "").startswith("picker_entry:")


async def _title(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id
    return f"Pick a date (lang={lang})"


# --- Config validation -----------------------------------------------------


class _MissingStates(StatesGroup):
    other = State()


def test_config_rejects_states_without_waiting_date() -> None:
    with pytest.raises(ValueError, match="waiting_date"):
        DatePickerConfig(
            states=_MissingStates,
            entry_filter=_EntryFilter(),
            title_text=_title,
            btn_cancel_label="",
        )


def test_config_entity_id_key_defaults_to_contact_id() -> None:
    cfg = DatePickerConfig(
        states=_PickerStates,
        entry_filter=_EntryFilter(),
        title_text=_title,
        btn_cancel_label="",
    )
    assert cfg.entity_id_key == "contact_id"


# --- Regression guard (S4b contract) ---------------------------------------


def test_router_registers_entry_handler_only() -> None:
    """S4b contract: day-select and CANCEL are consumer-registered.

    The libs/flows constructor only registers the entry handler (1 callback).
    """
    cfg = DatePickerConfig(
        states=_PickerStates,
        entry_filter=_EntryFilter(),
        title_text=_title,
        btn_cancel_label="◀ Отмена",
    )
    router = create_date_picker_router(cfg)
    assert len(router.callback_query.handlers) == 1


# --- Public helpers -------------------------------------------------------


def test_build_calendar_returns_styled_calendar() -> None:
    cal = build_calendar("ru")
    assert isinstance(cal, StyledCalendar)


def test_build_calendar_uz_returns_styled_calendar() -> None:
    cal = build_calendar("uz")
    assert isinstance(cal, StyledCalendar)


def test_build_calendar_unknown_lang_returns_styled_calendar() -> None:
    cal = build_calendar("xx-unknown")
    assert isinstance(cal, StyledCalendar)


async def test_build_date_context_reads_fsm_data(dp: Dispatcher) -> None:
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    state = FSMContext(storage=dp.storage, key=key)
    await state.update_data(
        contact_id=11,
        entry_thread_id=3,
        entry_msg_id=100,
    )

    cb = CallbackQuery.model_construct(
        id="x",
        from_user=User(id=42, is_bot=False, first_name="T"),
        chat_instance="ci",
        data="trigger",
    )
    tid, eid, msg_id = await build_date_context(cb, state)
    assert tid == 42
    assert eid == 11
    assert msg_id == 100


async def test_build_date_context_custom_entity_id_key(
    dp: Dispatcher,
) -> None:
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    state = FSMContext(storage=dp.storage, key=key)
    await state.update_data(
        girl_id=77,
        entry_thread_id=0,
        entry_msg_id=50,
    )
    cb = CallbackQuery.model_construct(
        id="x",
        from_user=User(id=42, is_bot=False, first_name="T"),
        chat_instance="ci",
        data="trigger",
    )
    _tid, eid, _msg_id = await build_date_context(cb, state, entity_id_key="girl_id")
    assert eid == 77
