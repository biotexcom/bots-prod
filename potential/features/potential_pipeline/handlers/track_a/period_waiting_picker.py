"""DatePickerFlow instance for "Ждём месячные" -- initial scheduling.

Entry: NOT a CallbackData filter -- the dispatcher (Task 8) explicitly
calls `enter_period_picker(callback, state, contact_id)` for EMPTY and
CLOSED_* states (per period-flow.md "Точка входа" §1-§2).

build_router(): wraps `create_date_picker_router` with on_selected +
cancel_to closures that re-render the main card after save/cancel.
"""

from __future__ import annotations

from datetime import date

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
)
from aiogram_calendar import SimpleCalendar

from libs.flows.date_picker import DatePickerConfig, create_date_picker_router
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.states import CardSG
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodWaitingTemplates,
)
from potential.services.protocols import CardFetcher, PeriodWaitingSaver

logger = structlog.get_logger(__name__)


class PeriodWaitingPickerSG(StatesGroup):
    waiting_date = State()


class _NeverEntry(Filter):
    """Entry happens via `enter_period_picker`, never via a filter."""

    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


async def enter_period_picker(
    callback: CallbackQuery, state: FSMContext, contact_id: int,
) -> None:
    """Switch the card message into the DatePicker calendar for expected_date.

    Called by the PotCard.PERIOD dispatcher for EMPTY/CLOSED_* states.
    """
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None

    lang = _lang_var.get()
    locale_name = "ru_RU" if lang == "ru" else "uz_UZ"
    try:
        calendar = SimpleCalendar(locale=locale_name)
    except Exception as e:  # noqa: BLE001 -- locale.Error subclass
        logger.warning(
            "date_picker_locale_fallback",
            requested=locale_name,
            error=type(e).__name__,
        )
        calendar = SimpleCalendar()
    kb = await calendar.start_calendar()
    kb.inline_keyboard.append(
        [
            InlineKeyboardButton(
                text=PeriodWaitingTemplates.btn_cancel_step(),
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ],
    )
    # MaybeInaccessibleMessage doesn't carry message_thread_id; fall back to 0.
    thread_id = getattr(callback.message, "message_thread_id", None) or 0
    await state.update_data(
        contact_id=contact_id,
        entry_thread_id=thread_id,
        entry_msg_id=callback.message.message_id,
    )
    await state.set_state(PeriodWaitingPickerSG.waiting_date)
    title = PeriodWaitingTemplates.picker_title()
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=title,
        reply_markup=kb,
    )
    logger.info(
        "period_waiting_picker_entered",
        telegram_id=callback.from_user.id,
        contact_id=contact_id,
    )


async def _title_text(
    telegram_id: int, entity_id: int, lang: str,
) -> str:
    _ = telegram_id, entity_id, lang  # required signature
    return PeriodWaitingTemplates.picker_title()


def _make_on_selected(
    *, saver: PeriodWaitingSaver, card_fetcher: CardFetcher,
):
    async def on_selected(
        bot: Bot,
        telegram_id: int,
        thread_id: int,
        entity_id: int,
        entry_msg_id: int,
        chosen: date,
    ) -> None:
        _ = thread_id  # reserved for future topic-aware paths
        await saver.save_waiting_period(
            contact_id=entity_id,
            telegram_id=telegram_id,
            expected_date=chosen,
        )
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot, telegram_id, card, msg_id=entry_msg_id,
        )

    return on_selected


def _make_cancel_to(*, card_fetcher: CardFetcher, state: FSMContext | None = None):
    """Re-render main card on cancel. entity_id restored into FSM data here
    (PM-S4-2: sub-card click after cancel needs `contact_id` in FSM)."""
    _ = state  # signature convenience; FSM restore happens via state.update_data
    # below inside the closure's own state argument? We do NOT get state passed
    # to cancel_to. The libs/flows cancel handler does `state.set_state(None)`
    # which preserves data including `contact_id`. So here we only re-render.

    async def cancel_to(
        bot: Bot,
        telegram_id: int,
        thread_id: int,
        entity_id: int,
        msg_id: int,
    ) -> None:
        _ = thread_id  # reserved for future topic-aware paths
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot, telegram_id, card, msg_id=msg_id,
        )

    return cancel_to


def build_router(
    *,
    saver: PeriodWaitingSaver,
    card_fetcher: CardFetcher,
) -> Router:
    """Build the DatePickerFlow Router for period_waiting scheduling."""
    _ = F  # imported for parity with sibling modules
    config = DatePickerConfig(
        states=PeriodWaitingPickerSG,
        entry_filter=_NeverEntry(),
        title_text=_title_text,
        btn_cancel_label=PeriodWaitingTemplates.btn_cancel_step(),
        on_selected=_make_on_selected(saver=saver, card_fetcher=card_fetcher),
        cancel_to=_make_cancel_to(card_fetcher=card_fetcher),
    )
    return create_date_picker_router(config)


# CardSG is re-exported so sibling modules can re-set it after cancel.
__all__ = [
    "CardSG",
    "PeriodWaitingPickerSG",
    "build_router",
    "enter_period_picker",
]
