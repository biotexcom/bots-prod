"""PM-S4-1 regression: OnSelected and cancel_to both receive entity_id."""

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

_ENTRY_CALLBACK = "ent_entry:1"


class _SG(StatesGroup):
    waiting_date = State()


class _EntryFilter(Filter):
    async def __call__(self, cb: CallbackQuery) -> bool:
        return (cb.data or "").startswith("ent_entry:")


async def _prime(dp: Dispatcher, bot: MockTelegramBot, contact_id: int) -> None:
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey

    key = StorageKey(
        bot_id=bot.bot.id,
        chat_id=bot.chat_id,
        user_id=bot.user_id,
        thread_id=bot.message_thread_id,
    )
    fsm = FSMContext(storage=dp.fsm.storage, key=key)
    await fsm.update_data(contact_id=contact_id)


async def _seed_entry(bot: MockTelegramBot) -> None:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="pick", callback_data=_ENTRY_CALLBACK),
            ]
        ],
    )
    await bot.bot.send_message(
        chat_id=bot.chat_id,
        text="pre",
        reply_markup=kb,
    )


async def test_on_selected_receives_entity_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    title = AsyncMock(return_value="Pick")
    on_selected = AsyncMock()
    cancel_to = AsyncMock()
    dp = Dispatcher(fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    config = DatePickerConfig(
        states=_SG,
        entry_filter=_EntryFilter(),
        title_text=title,
        btn_cancel_label="◀",
        on_selected=on_selected,
        cancel_to=cancel_to,
    )
    dp.include_router(create_date_picker_router(config))

    async def fake_process(
        _self: object,
        _cb: object,
        _cd: object,
    ) -> tuple[bool, date]:
        return True, date(2026, 5, 1)

    from aiogram_calendar import SimpleCalendar

    monkeypatch.setattr(SimpleCalendar, "process_selection", fake_process)

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime(dp, bot, contact_id=12345)
        await _seed_entry(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        await bot.click_button("simple_calendar:DAY:2026:5:1")

    on_selected.assert_awaited_once()
    # Signature: (bot, telegram_id, thread_id, entity_id, entry_msg_id, chosen_date)
    args = on_selected.call_args.args
    assert args[3] == 12345
    assert args[5] == date(2026, 5, 1)


async def test_cancel_to_receives_entity_id() -> None:
    title = AsyncMock(return_value="Pick")
    on_selected = AsyncMock()
    cancel_to = AsyncMock()
    dp = Dispatcher(fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    config = DatePickerConfig(
        states=_SG,
        entry_filter=_EntryFilter(),
        title_text=title,
        btn_cancel_label="◀ Отмена",
        on_selected=on_selected,
        cancel_to=cancel_to,
    )
    dp.include_router(create_date_picker_router(config))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime(dp, bot, contact_id=99999)
        await _seed_entry(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        await bot.click_button_by_text("◀ Отмена")

    cancel_to.assert_awaited_once()
    # Signature: (bot, telegram_id, thread_id, entity_id, msg_id)
    args = cancel_to.call_args.args
    assert args[3] == 99999
