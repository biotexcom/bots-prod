"""DatePickerFlow instance for "Ждём месячные" -- initial scheduling.

Entry: NOT a CallbackData filter -- the dispatcher explicitly calls
`enter_period_picker(callback, state, contact_id)` for EMPTY and CLOSED_*
states (per period-flow.md "Точка входа" §1-§2). The parent router owns
day-select + CANCEL via @inject.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
    make_flow_screen_builder,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.features.potential_pipeline.states import CardSG
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.features.potential_pipeline.templates.period_templates import (
    PeriodWaitingTemplates,
)
from apps.potential.services.protocols import CardFetcher, PeriodWaitingSaver
from libs.core.config import Settings
from libs.core.i18n import _lang_var
from libs.flows.date_picker import (
    DatePickerConfig,
    build_calendar,
    build_date_context,
    create_date_picker_router,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.telegram.calendar import CalendarCallback
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)


class PeriodWaitingPickerSG(StatesGroup):
    waiting_date = State()


class _NeverEntry(Filter):
    """Entry happens via `enter_period_picker`, never via a filter."""

    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


async def enter_period_picker(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    card_fetcher: CardFetcher | None = None,
) -> None:
    """Switch the card message into the DatePicker calendar for expected_date.

    Called by the PotCard.PERIOD dispatcher for EMPTY/CLOSED_* states.
    """
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None

    lang = _lang_var.get()
    calendar = build_calendar(lang)
    kb = await calendar.start_calendar()
    kb.inline_keyboard.append(
        [
            styled_button(
                PeriodWaitingTemplates.btn_cancel_step(),
                FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                style="primary",
            ),
        ],
    )
    thread_id = getattr(callback.message, "message_thread_id", None) or 0
    await state.update_data(
        contact_id=contact_id,
        entry_thread_id=thread_id,
        entry_msg_id=callback.message.message_id,
    )
    if card_fetcher:
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=callback.from_user.id,
        )
        header_block = build_flow_screen_text(card=card, track_context="period")
        text = f"{header_block}\n\n{ActionPrompts.period_waiting_date()}"
    else:
        text = PeriodWaitingTemplates.picker_title()
    await state.set_state(PeriodWaitingPickerSG.waiting_date)
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=text,
        reply_markup=kb,
    )
    logger.info(
        "period_waiting_picker_entered",
        telegram_id=callback.from_user.id,
        contact_id=contact_id,
    )


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return PeriodWaitingTemplates.picker_title()


def create_period_waiting_router() -> Router:
    """FSM constructor + @inject day-select + @inject CANCEL."""
    config = DatePickerConfig(
        states=PeriodWaitingPickerSG,
        entry_filter=_NeverEntry(),
        title_text=_title_text,
        btn_cancel_label=FlowPrompts.calendar_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="period"),
    )
    parent = Router(name="period_waiting_picker")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        StateFilter(PeriodWaitingPickerSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def on_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        saver: FromDishka[PeriodWaitingSaver],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen is not None
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        # PM-S3-4: clear before business logic.
        await state.clear()
        await saver.save_waiting_period(
            contact_id=entity_id,
            telegram_id=telegram_id,
            expected_date=chosen.date(),
        )
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(PeriodWaitingPickerSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        # PM-S4-3: preserve FSM data.
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )

    return parent


__all__ = [
    "CardSG",
    "PeriodWaitingPickerSG",
    "create_period_waiting_router",
    "enter_period_picker",
]
