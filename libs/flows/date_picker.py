"""DatePickerFlow -- thin wrapper around aiogram_calendar.SimpleCalendar.

One FSM state `waiting_date`. Consumer supplies on_selected(date) +
cancel_to. Title line + cancel label bilingual via consumer callbacks
(they read _lang_var themselves).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date

import structlog
from aiogram import Bot, Router
from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    Message,
)
from aiogram_calendar import SimpleCalendar, SimpleCalendarCallback

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)

AsyncTitleGetter = Callable[[int, int, str], Awaitable[str]]
# OnSelected: (bot, telegram_id, thread_id, entity_id, entry_msg_id, chosen_date)
OnSelected = Callable[[Bot, int, int, int, int, date], Awaitable[None]]
# CancelTo: (bot, telegram_id, thread_id, entity_id, msg_id)
CancelTo = Callable[[Bot, int, int, int, int], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class DatePickerConfig:
    states: type[StatesGroup]
    entry_filter: Filter
    title_text: AsyncTitleGetter
    btn_cancel_label: str
    on_selected: OnSelected
    cancel_to: CancelTo
    # FSM data key the consumer populates on entry.
    entity_id_key: str = "contact_id"

    def __post_init__(self) -> None:
        names = {s.split(":")[-1] for s in self.states.__state_names__}
        if "waiting_date" not in names:
            msg = "DatePickerConfig.states must define a `waiting_date` state"
            raise ValueError(msg)

    def state(self, name: str) -> State:
        resolved = getattr(self.states, name)
        if not isinstance(resolved, State):
            msg = f"States group attribute {name!r} is not a State"
            raise TypeError(msg)
        return resolved


def _build_calendar(lang: str) -> SimpleCalendar:
    """Build SimpleCalendar, falling back to English on missing system locale.

    Production images MUST `locale-gen ru_RU.UTF-8 uz_UZ.UTF-8` so month
    abbreviations render correctly. If the image is missing the locale
    (CI, dev laptops), we gracefully fall back to English labels -- only
    month/weekday abbreviations are affected; our own title + cancel
    caption come from `DatePickerConfig` and are always bilingual.
    """
    locale_name = "ru_RU" if lang == "ru" else "uz_UZ"
    try:
        return SimpleCalendar(locale=locale_name)
    except Exception as e:  # calendar.different_locale -> locale.Error
        logger.warning(
            "date_picker_locale_fallback",
            requested=locale_name,
            error=type(e).__name__,
        )
        return SimpleCalendar()


def create_date_picker_router(config: DatePickerConfig) -> Router:
    router = Router(name=f"date_picker:{config.states.__full_group_name__}")

    @router.callback_query(config.entry_filter)
    async def _on_entry(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        title = await config.title_text(cb.from_user.id, entity_id, lang)
        kb = await _build_calendar(lang).start_calendar()
        # Append cancel row.
        kb.inline_keyboard.append(
            [
                InlineKeyboardButton(
                    text=config.btn_cancel_label,
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ]
        )
        await state.update_data(
            entry_thread_id=cb.message.message_thread_id or 0,
            entry_msg_id=cb.message.message_id,
        )
        await state.set_state(config.state("waiting_date"))
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=cb.message.message_id,
            text=title,
            reply_markup=kb,
        )
        logger.info(
            "date_picker_flow_started",
            flow_type=router.name,
            contact_id=entity_id,
            telegram_id=cb.from_user.id,
        )

    @router.callback_query(
        config.state("waiting_date"),
        SimpleCalendarCallback.filter(),
    )
    async def _on_calendar_step(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
        state: FSMContext,
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        lang = _lang_var.get()
        calendar = _build_calendar(lang)
        selected, chosen_date = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        data = await state.get_data()
        entry_msg_id = int(data["entry_msg_id"])
        thread_id = int(data["entry_thread_id"])
        entity_id = int(data[config.entity_id_key])
        # PM-S3-4: clear BEFORE on_selected -- if the consumer's callback
        # fails, next entry starts with a clean FSM.
        await state.clear()
        await config.on_selected(
            cb.bot,
            cb.from_user.id,
            thread_id,
            entity_id,
            entry_msg_id,
            chosen_date,
        )

    @router.callback_query(config.state("waiting_date"), FlowStepCb.filter())
    async def _on_cancel(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        msg_id = int(data.get("entry_msg_id", 0))
        thread_id = int(data.get("entry_thread_id", 0))
        entity_id = int(data.get(config.entity_id_key, 0))
        # PM-S4-3: preserve FSM data on cancel -- consumer's cancel_to may
        # re-render a sub-card that needs `contact_id` from FSM data.
        await state.set_state(None)
        await config.cancel_to(cb.bot, cb.from_user.id, thread_id, entity_id, msg_id)

    return router
