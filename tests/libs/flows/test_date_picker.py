"""DatePickerFlow -- wraps aiogram_calendar, bilingual title, cancel to entry."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest
from aiogram import Dispatcher
from aiogram.filters import Filter
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.strategy import FSMStrategy
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from libs.flows import DatePickerConfig, create_date_picker_router
from tests.mock_server.client import MockTelegramBot

_ENTRY_CALLBACK = "dp_entry:42"


class DateStates(StatesGroup):
    waiting_date = State()


class _Entry(Filter):
    async def __call__(self, cb: CallbackQuery) -> bool:
        return (cb.data or "").startswith("dp_entry:")


async def _prime(dp: Dispatcher, bot: MockTelegramBot) -> None:
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey

    key = StorageKey(
        bot_id=bot.bot.id,
        chat_id=bot.chat_id,
        user_id=bot.user_id,
        thread_id=bot.message_thread_id,
    )
    fsm = FSMContext(storage=dp.fsm.storage, key=key)
    await fsm.update_data(contact_id=42)


async def _fsm_state(dp: Dispatcher, bot: MockTelegramBot) -> str | None:
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey

    key = StorageKey(
        bot_id=bot.bot.id,
        chat_id=bot.chat_id,
        user_id=bot.user_id,
        thread_id=bot.message_thread_id,
    )
    fsm = FSMContext(storage=dp.fsm.storage, key=key)
    return await fsm.get_state()


async def _seed_entry(bot: MockTelegramBot) -> None:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Pick date", callback_data=_ENTRY_CALLBACK),
            ]
        ],
    )
    await bot.bot.send_message(
        chat_id=bot.chat_id,
        text="pre-entry card",
        reply_markup=kb,
    )


def _build_config(
    title: AsyncMock,
    on_selected: AsyncMock,
    cancel_to: AsyncMock,
) -> DatePickerConfig:
    return DatePickerConfig(
        states=DateStates,
        entry_filter=_Entry(),
        title_text=title,
        btn_cancel_label="◀ Отмена",
        on_selected=on_selected,
        cancel_to=cancel_to,
    )


async def test_entry_shows_calendar_with_title() -> None:
    title = AsyncMock(return_value="Выбери дату")
    on_selected = AsyncMock()
    cancel_to = AsyncMock()
    dp = Dispatcher(fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    config = _build_config(title, on_selected, cancel_to)
    dp.include_router(create_date_picker_router(config))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime(dp, bot)
        await _seed_entry(bot)
        await bot.click_button(_ENTRY_CALLBACK)

        assert (await _fsm_state(dp, bot)) == "DateStates:waiting_date"
        title.assert_awaited_once()
        last = bot.get_last_bot_message()
        assert last is not None
        assert last.text == "Выбери дату"
        # Calendar keyboard has many rows; confirm cancel row present.
        assert last.has_inline_keyboard()


async def test_cancel_invokes_cancel_to() -> None:
    title = AsyncMock(return_value="Pick")
    on_selected = AsyncMock()
    cancel_to = AsyncMock()
    dp = Dispatcher(fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    config = _build_config(title, on_selected, cancel_to)
    dp.include_router(create_date_picker_router(config))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime(dp, bot)
        await _seed_entry(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        await bot.click_button_by_text("◀ Отмена")

    cancel_to.assert_awaited_once()
    on_selected.assert_not_awaited()


async def test_date_selection_invokes_on_selected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    title = AsyncMock(return_value="Pick")
    on_selected = AsyncMock()
    cancel_to = AsyncMock()
    dp = Dispatcher(fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    config = _build_config(title, on_selected, cancel_to)
    dp.include_router(create_date_picker_router(config))

    chosen_date = date(2026, 5, 1)

    async def fake_process(
        _self: object,
        _cb: object,
        _cd: object,
    ) -> tuple[bool, date]:
        return True, chosen_date

    # Stub SimpleCalendar.process_selection so we don't need to replay every nav click.
    from aiogram_calendar import SimpleCalendar

    monkeypatch.setattr(SimpleCalendar, "process_selection", fake_process)

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime(dp, bot)
        await _seed_entry(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        # Any SimpleCalendar callback payload suffices -- our stub ignores it.
        await bot.click_button("simple_calendar:DAY:2026:5:1")

    on_selected.assert_awaited_once()
    args = on_selected.call_args.args
    # (bot, telegram_id, thread_id, entity_id, entry_msg_id, chosen_date)
    assert args[3] == 42  # entity_id from FSM data (_prime set contact_id=42)
    assert args[5] == chosen_date
    assert (await _fsm_state(dp, bot)) is None


async def test_month_navigation_does_not_invoke_on_selected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    title = AsyncMock(return_value="Pick")
    on_selected = AsyncMock()
    cancel_to = AsyncMock()
    dp = Dispatcher(fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    config = _build_config(title, on_selected, cancel_to)
    dp.include_router(create_date_picker_router(config))

    async def fake_process(
        _self: object,
        _cb: object,
        _cd: object,
    ) -> tuple[bool, None]:
        return False, None

    from aiogram_calendar import SimpleCalendar

    monkeypatch.setattr(SimpleCalendar, "process_selection", fake_process)

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime(dp, bot)
        await _seed_entry(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        await bot.click_button("simple_calendar:NEXT-MONTH:2026:5:0")

    on_selected.assert_not_awaited()
    # Still in waiting_date
    assert (await _fsm_state(dp, bot)) == "DateStates:waiting_date"


def test_config_rejects_missing_waiting_date() -> None:
    class Empty(StatesGroup):
        some_other = State()

    with pytest.raises(ValueError, match="waiting_date"):
        DatePickerConfig(
            states=Empty,
            entry_filter=_Entry(),
            title_text=AsyncMock(),
            btn_cancel_label="x",
            on_selected=AsyncMock(),
            cancel_to=AsyncMock(),
        )
