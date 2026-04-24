"""DatePickerFlow -- thin wrapper around aiogram_calendar.SimpleCalendar.

One FSM state `waiting_date`. CONSUMER registers the day-select AND cancel
handlers via @inject on the parent router (see .claude/rules/handlers.md §37).

Calendar handler split rule (CRITICAL): `SimpleCalendarCallback.filter()`
matches BOTH month-nav AND day-select events. `SimpleCalendar.process_selection`
returns `(selected: bool, date)` — return False means the event was a nav
click and the side-effect (calendar edit) has been applied; return True
means the date was chosen. The consumer's day-select handler MUST register
ONE handler that handles BOTH cases, returning early on `not selected`.
libs/flows/date_picker MUST NOT register any `SimpleCalendarCallback.filter()`
handler after S4b.
"""

from __future__ import annotations

import locale as _locale
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import structlog
from aiogram import Router
from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    Message,
)
from aiogram_calendar import SimpleCalendar

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)

AsyncTitleGetter = Callable[[int, int, str], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class DatePickerConfig:
    states: type[StatesGroup]
    entry_filter: Filter
    title_text: AsyncTitleGetter
    btn_cancel_label: str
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


def build_calendar(lang: str) -> SimpleCalendar:
    """Build SimpleCalendar, falling back to English on missing system locale.

    Production images MUST `locale-gen ru_RU.UTF-8 uz_UZ.UTF-8` so month
    abbreviations render correctly. If the image is missing the locale
    (CI, dev laptops), we gracefully fall back to English labels -- only
    month/weekday abbreviations are affected; our own title + cancel
    caption come from `DatePickerConfig` and are always bilingual.
    """
    # Glibc requires the .UTF-8 suffix in setlocale(LC_TIME, ...) — bare
    # 'ru_RU' is rejected as "unsupported locale setting" even when
    # `locale -a` lists it. aiogram_calendar passes our string directly.
    locale_name = "ru_RU.UTF-8" if lang == "ru" else "uz_UZ.UTF-8"
    try:
        return SimpleCalendar(locale=locale_name)
    except (_locale.Error, OSError) as e:
        logger.warning(
            "date_picker_locale_fallback",
            requested=locale_name,
            error=type(e).__name__,
        )
        return SimpleCalendar()


async def build_date_context(
    cb: CallbackQuery,
    state: FSMContext,
    entity_id_key: str = "contact_id",
) -> tuple[int, int, int]:
    """Public helper: consumer's day-select / CANCEL handler reads context.

    Returns (telegram_id, entity_id, entry_msg_id). Missing FSM keys raise
    KeyError; consumer guards via `data.get(...)` + early return if needed
    (the common cancel path uses .get() with 0 default).
    """
    assert cb.from_user is not None
    data = await state.get_data()
    return (
        cb.from_user.id,
        int(data[entity_id_key]),
        int(data["entry_msg_id"]),
    )


def create_date_picker_router(config: DatePickerConfig) -> Router:
    """Build the Router with the FSM entry handler ONLY.

    Day-select (SimpleCalendarCallback) and CANCEL (FlowStepCb.filter(CANCEL))
    are registered by the CONSUMER on the parent router via @inject. Rationale:
    consumers need Dishka-resolved business services (CardFetcher, PeriodService)
    to re-render cards after the date is chosen, which closures can't provide
    cleanly without the old on_selected / cancel_to callback hooks.
    """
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
        kb = await build_calendar(lang).start_calendar()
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

    return router
