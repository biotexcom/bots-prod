"""DatePickerFlow -- calendar entry via StyledCalendar.

One FSM state `waiting_date`. CONSUMER registers the day-select AND cancel
handlers via @inject on the parent router (see .claude/rules/handlers-potential.md §37).

Calendar handler split rule (CRITICAL): `CalendarCallback.filter()`
matches BOTH month-nav AND day-select events. `StyledCalendar.process_selection`
returns `(selected: bool, date)` — return False means the event was a nav
click and the side-effect (calendar edit) has been applied; return True
means the date was chosen. The consumer's day-select handler MUST register
ONE handler that handles BOTH cases, returning early on `not selected`.
libs/flows/date_picker MUST NOT register any `CalendarCallback.filter()`
handler after S4b.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import structlog
from aiogram import Router
from aiogram.filters import Filter
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    Message,
)

from libs.core.i18n import _lang_var
from libs.flows.text_input_llm import (
    AsyncScreenBuilder,
    FlowStepAction,
    FlowStepCb,
    _prepend_screen_header,
)
from libs.telegram.calendar import StyledCalendar
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)


def _extract_contact_id(callback_data: CallbackData | None) -> int | None:
    """Read `contact_id` from the unpacked callback_data, if present.

    Phase S6-0b: sub-card CallbackData carries `contact_id` directly so a
    fresh entry after `state.clear()` does not depend on FSM data. Returns
    None when the field is absent (e.g. consumer-driven entries that go
    through `enter_*_picker(...)` and pre-populate FSM themselves).
    """
    if callback_data is None:
        return None
    raw = getattr(callback_data, "contact_id", None)
    if raw is None:
        return None
    return int(raw)


AsyncTitleGetter = Callable[[int, int, str], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class DatePickerConfig:
    states: type[StatesGroup]
    entry_filter: Filter
    title_text: AsyncTitleGetter
    btn_cancel_label: str
    # FSM data key the consumer populates on entry.
    entity_id_key: str = "contact_id"
    screen_builder: AsyncScreenBuilder | None = None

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


def build_calendar(lang: str) -> StyledCalendar:
    """Build StyledCalendar with bilingual month/weekday names."""
    return StyledCalendar(lang=lang)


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

    Day-select (CalendarCallback) and CANCEL (FlowStepCb.filter(CANCEL))
    are registered by the CONSUMER on the parent router via @inject. Rationale:
    consumers need Dishka-resolved business services (CardFetcher, PeriodService)
    to re-render cards after the date is chosen, which closures can't provide
    cleanly without the old on_selected / cancel_to callback hooks.
    """
    router = Router(name=f"date_picker:{config.states.__full_group_name__}")

    @router.callback_query(config.entry_filter)
    async def _on_entry(
        cb: CallbackQuery,
        state: FSMContext,
        callback_data: CallbackData | None = None,
        dishka_container: Any = None,
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        contact_id_from_cb = _extract_contact_id(callback_data)
        if contact_id_from_cb is not None:
            entry_data: dict[str, Any] = {config.entity_id_key: contact_id_from_cb}
            await state.update_data(entry_data)
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        title = await config.title_text(cb.from_user.id, entity_id, lang)
        title = await _prepend_screen_header(
            title,
            screen_builder=config.screen_builder,
            telegram_id=cb.from_user.id,
            entity_id=entity_id,
            container=dishka_container,
        )
        kb = await build_calendar(lang).start_calendar()
        kb.inline_keyboard.append(
            [
                styled_button(
                    config.btn_cancel_label,
                    FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                    style="primary",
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
