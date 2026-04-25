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
from datetime import datetime
from typing import Any, Final

import structlog
from aiogram import Router
from aiogram.filters import Filter
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram_calendar import SimpleCalendar

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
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

# Whitelist guard for stripping the library's last "extras" row.
# Upstream `aiogram_calendar.SimpleCalendar.start_calendar` always appends
# a final row containing `[Cancel, ' ', Today]` (English captions hardcoded
# unless `cancel_btn` / `today_btn` are passed). We strip that row because
# the consumer renders its own bilingual `◀ Отмена / ◀ Bekor qilish` button
# via `DatePickerConfig.btn_cancel_label`. The "Today" button has no
# bilingual story and is redundant given the highlighted current day cell.
_LIBRARY_TAIL_TEXTS: Final[frozenset[str]] = frozenset({"Cancel", "Today"})


class _NoExtrasCalendar(SimpleCalendar):  # type: ignore[misc]  # aiogram_calendar has no stubs (Any base)
    """SimpleCalendar variant that drops the final `[Cancel, _, Today]` row.

    aiogram_calendar's `SimpleCalendar.start_calendar` ALWAYS appends a
    cancel/today row at the bottom of the markup; the library exposes
    no flag to disable it. We override `start_calendar` and pop the
    last row IFF its first button text matches `_LIBRARY_TAIL_TEXTS`
    (whitelist guard — protects against library upgrades that change
    the tail-row layout). Day-grid is NEVER popped because day cells
    contain numeric strings (or " " for padding), not "Cancel"/"Today".

    NOTE: the plan section called this `_get_month`; in our pinned
    `aiogram_calendar` version `start_calendar` is the actual public
    builder (the library has no `_get_month`). The whitelist guard
    keeps the override safe across minor upgrades.
    """

    async def start_calendar(
        self,
        year: int | None = None,
        month: int | None = None,
    ) -> InlineKeyboardMarkup:
        # Forward to library defaults (current year/month) when caller
        # didn't pin a date. The parent's defaults are frozen at class
        # def time (datetime.now() at import) — bypassing them with
        # `now()` here keeps the calendar fresh across long-running
        # processes.
        if year is None:
            year = datetime.now().year
        if month is None:
            month = datetime.now().month
        markup: InlineKeyboardMarkup = await super().start_calendar(year, month)
        rows = markup.inline_keyboard
        if rows and rows[-1] and rows[-1][0].text in _LIBRARY_TAIL_TEXTS:
            rows.pop()
        return markup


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
        return _NoExtrasCalendar(locale=locale_name)
    except (_locale.Error, OSError) as e:
        logger.warning(
            "date_picker_locale_fallback",
            requested=locale_name,
            error=type(e).__name__,
        )
        return _NoExtrasCalendar()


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
    async def _on_entry(
        cb: CallbackQuery,
        state: FSMContext,
        callback_data: CallbackData | None = None,
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        # PM-S6-0b: read contact_id from the unpacked callback_data so a fresh
        # SAVE that called `state.clear()` does not break entry. Inner steps
        # (waiting_date) keep reading FSM (the flow contract is unchanged
        # after entry).
        contact_id_from_cb = _extract_contact_id(callback_data)
        if contact_id_from_cb is not None:
            entry_data: dict[str, Any] = {config.entity_id_key: contact_id_from_cb}
            await state.update_data(entry_data)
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
