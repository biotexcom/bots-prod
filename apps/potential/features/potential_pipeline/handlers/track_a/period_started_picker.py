from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from dishka.integrations.aiogram import FromDishka, inject

from apps.potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.features.potential_pipeline.render.sub_period import (
    fire_and_forget_sub_period_render,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.services.protocols import CardFetcher, PeriodWaitingCompleter
from libs.core.config import Settings
from libs.core.i18n import _lang_var
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.telegram.calendar import CalendarCallback
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)


class PeriodStartedPickerSG(StatesGroup):
    waiting_date = State()


def create_period_started_picker_router() -> Router:
    parent = Router(name="period_started_picker")

    @parent.callback_query(
        PeriodSub.filter(F.action == PeriodSubAction.WAITING_START_COKE)
    )
    @inject
    async def on_entry(
        cb: CallbackQuery,
        callback_data: PeriodSub,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        assert isinstance(cb.message, Message)
        contact_id = callback_data.contact_id
        telegram_id = cb.from_user.id

        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card.period.waiting_event_id is None:
            logger.warning(
                "period_started_no_active_waiting",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            fire_and_forget_card_render(
                bot,
                telegram_id,
                card,
                msg_id=cb.message.message_id,
                webapp_url=settings.call.webapp_url,
            )
            return

        lang = _lang_var.get()
        cal = build_calendar(lang)
        kb = await cal.start_calendar()
        kb.inline_keyboard.append(
            [
                styled_button(
                    FlowPrompts.calendar_cancel_label(),
                    FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                    style="primary",
                ),
            ],
        )
        await state.update_data(
            contact_id=contact_id,
            entry_msg_id=cb.message.message_id,
            entry_thread_id=cb.message.message_thread_id or 0,
            waiting_event_id=card.period.waiting_event_id,
        )
        await state.set_state(PeriodStartedPickerSG.waiting_date)
        header = build_flow_screen_text(card=card, track_context="period")
        await edit_message(
            bot,
            chat_id=telegram_id,
            message_id=cb.message.message_id,
            text=f"{header}\n\n{ActionPrompts.period_started_date()}",
            reply_markup=kb,
        )
        logger.info(
            "period_started_picker_entered",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    @parent.callback_query(
        StateFilter(PeriodStartedPickerSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        contact_id = int(data.get("contact_id", 0))
        telegram_id = cb.from_user.id
        entry_msg_id = int(data.get("entry_msg_id", 0))

        await state.set_state(None)
        if not contact_id:
            return
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_period_render(
            bot,
            telegram_id,
            card=card,
            state=card.period,
            msg_id=entry_msg_id,
        )
        logger.info(
            "period_started_picker_cancelled",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    @parent.callback_query(
        StateFilter(PeriodStartedPickerSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def on_calendar(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        completer: FromDishka[PeriodWaitingCompleter],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        lang = _lang_var.get()
        cal = build_calendar(lang)
        selected, chosen_dt = await cal.process_selection(cb, callback_data)
        if not selected:
            return

        assert chosen_dt is not None
        data = await state.get_data()
        contact_id = int(data["contact_id"])
        telegram_id = cb.from_user.id
        waiting_event_id = int(data["waiting_event_id"])
        entry_msg_id = int(data["entry_msg_id"])

        await state.clear()
        await completer.complete_period_waiting(
            contact_id=contact_id,
            telegram_id=telegram_id,
            previous_waiting_event_id=waiting_event_id,
            period_date=chosen_dt.date(),
        )
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )
        logger.info(
            "period_started_via_picker",
            telegram_id=telegram_id,
            contact_id=contact_id,
            period_date=chosen_dt.date().isoformat(),
        )

    return parent


__all__ = ["PeriodStartedPickerSG", "create_period_started_picker_router"]
