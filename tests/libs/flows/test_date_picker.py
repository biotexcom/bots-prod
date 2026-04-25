"""DatePickerFlow — FSM entry only (S4b contract).

Day-select + CANCEL moved to consumer @inject handlers. Full FSM cycle is
tested via the Track A consumer tests in
`tests/potential/features/potential_pipeline/handlers/track_a/`.
"""

from __future__ import annotations

import inspect

import pytest
from aiogram import Dispatcher
from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, User
from aiogram_calendar import SimpleCalendar

from libs.flows import (
    DatePickerConfig,
    build_calendar,
    build_date_context,
    create_date_picker_router,
)
from libs.flows.date_picker import _LIBRARY_TAIL_TEXTS, _NoExtrasCalendar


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


def test_build_calendar_is_public_and_returns_calendar() -> None:
    cal = build_calendar("ru")
    assert cal is not None
    # SimpleCalendar has `start_calendar` method
    assert hasattr(cal, "start_calendar")


def test_build_calendar_falls_back_on_missing_locale() -> None:
    """Unknown lang falls back to English (no raise)."""
    cal = build_calendar("xx-unknown")
    assert cal is not None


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


# --- _NoExtrasCalendar — strips library Cancel/Today row -------------------
# Phase S6 Task 0a: aiogram_calendar appends a `[Cancel, _, Today]` row
# (English-only, hardcoded) to every calendar markup. Our subclass removes
# that row so the bilingual `◀ Отмена / ◀ Bekor qilish` button rendered by
# the consumer is the ONLY cancel control, and the calendar markup last row
# is ALWAYS the day-grid.


@pytest.mark.parametrize("lang", ["ru", "uz", "en"])
async def test_calendar_has_no_cancel_button(lang: str) -> None:
    """No button anywhere in the markup carries the library 'Cancel' text."""
    cal = build_calendar(lang)
    markup = await cal.start_calendar()
    all_texts = [btn.text for row in markup.inline_keyboard for btn in row]
    assert "Cancel" not in all_texts


@pytest.mark.parametrize("lang", ["ru", "uz", "en"])
async def test_calendar_has_no_today_button(lang: str) -> None:
    """No button anywhere in the markup carries the library 'Today' text."""
    cal = build_calendar(lang)
    markup = await cal.start_calendar()
    all_texts = [btn.text for row in markup.inline_keyboard for btn in row]
    assert "Today" not in all_texts


async def test_calendar_last_row_is_day_grid() -> None:
    """Invariant: after stripping, the LAST row is the day-grid.

    Day-grid buttons either carry day-number text (e.g. "1", "15", "31")
    with a DAY-act callback, or empty-padding text with the ignore
    callback. They NEVER carry "Cancel"/"Today".
    """
    cal = build_calendar("ru")
    markup = await cal.start_calendar(year=2026, month=4)
    last_row = markup.inline_keyboard[-1]
    for btn in last_row:
        assert btn.text not in _LIBRARY_TAIL_TEXTS
        # Day cells are either numeric (1..31) or " " padding.
        # Either is fine; what matters is it isn't a tail-row text.
        cb_data = btn.callback_data or ""
        # callback_data starts with the SimpleCalendar prefix; the act
        # token is either DAY or IGNORE — never CANCEL/TODAY.
        assert "CANCEL" not in cb_data
        assert "TODAY" not in cb_data


async def test_no_extras_calendar_empty_keyboard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When the parent returns an empty markup, subclass must not crash."""
    empty_markup = InlineKeyboardMarkup(inline_keyboard=[])

    async def _fake_start_calendar(
        self: SimpleCalendar,
        year: int = 2026,
        month: int = 4,
    ) -> InlineKeyboardMarkup:
        return empty_markup

    monkeypatch.setattr(
        SimpleCalendar,
        "start_calendar",
        _fake_start_calendar,
    )
    cal = _NoExtrasCalendar()
    result = await cal.start_calendar(2026, 4)
    assert result is empty_markup
    assert result.inline_keyboard == []


def test_no_extras_calendar_signature_introspection() -> None:
    """Library upgrade guard: parent `start_calendar` signature shape.

    If aiogram_calendar renames or re-shapes `start_calendar`, this test
    fails LOUDLY so we know to revisit `_NoExtrasCalendar.start_calendar`.
    """
    sig = inspect.signature(SimpleCalendar.start_calendar)
    params = list(sig.parameters.keys())
    assert params == ["self", "year", "month"], (
        f"SimpleCalendar.start_calendar signature changed: {params}. "
        "Re-check _NoExtrasCalendar override."
    )
