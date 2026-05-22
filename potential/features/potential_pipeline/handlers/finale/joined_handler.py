"""[🟢 Попала в программу] → DatePicker → mark_joined_program → card (S25 Bug 7)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.calendar import CalendarCallback
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts
from potential.errors import FinalePreconditionsNotMet, FinaleWriteError
from potential.features.potential_pipeline.callbacks import (
    FinalSub,
    FinalSubAction,
)
from potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.services.protocols import (
    CardFetcher,
    ProgramJoinedMarker,
)

logger = structlog.get_logger(__name__)


class JoinedPickerSG(StatesGroup):
    waiting_date = State()


def create_finale_joined_router() -> Router:
    router = Router(name="potential_pipeline_finale_joined")

    @router.callback_query(FinalSub.filter(F.action == FinalSubAction.JOINED))
    @flags.callback_answer(pre=False)
    @inject
    async def on_entry(
        cb: CallbackQuery,
        callback_data: FinalSub,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        assert cb.from_user is not None
        assert isinstance(cb.message, Message)
        telegram_id = cb.from_user.id
        contact_id = callback_data.contact_id

        contact_missing = False
        try:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
        except* ContactNotFoundError:
            contact_missing = True
        if contact_missing:
            callback_answer.text = MainCardTemplates.popup_contact_not_found()
            return

        pre = card.finale_preconditions
        if not pre.met:
            callback_answer.text = (
                MainCardTemplates.popup_finale_preconditions_not_met()
            )
            return

        assert pre.previous_coke_event_id is not None
        assert pre.previous_analysis_event_id is not None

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
            previous_coke_event_id=pre.previous_coke_event_id,
            previous_analysis_event_id=pre.previous_analysis_event_id,
        )
        await state.set_state(JoinedPickerSG.waiting_date)
        header = build_flow_screen_text(card=card)
        assert cb.bot is not None
        await edit_message(
            cb.bot,
            chat_id=telegram_id,
            message_id=cb.message.message_id,
            text=f"{header}\n\n{FlowPrompts.date_picker_flight()}",
            reply_markup=kb,
        )
        logger.info(
            "finale_joined_picker_started",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    @router.callback_query(
        StateFilter(JoinedPickerSG.waiting_date),
        CalendarCallback.filter(),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_calendar(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        service: FromDishka[ProgramJoinedMarker],
        card_fetcher: FromDishka[CardFetcher],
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
        entry_msg_id = int(data["entry_msg_id"])
        previous_coke = int(data["previous_coke_event_id"])
        previous_analysis = int(data["previous_analysis_event_id"])

        await state.clear()
        joined_date = chosen_dt.date()
        try:
            await service.mark_joined_program(
                contact_id=contact_id,
                telegram_id=telegram_id,
                previous_coke_event_id=previous_coke,
                previous_analysis_event_id=previous_analysis,
                joined_date=joined_date,
            )
        except FinalePreconditionsNotMet:
            callback_answer.text = MainCardTemplates.popup_finale_already_done()
            logger.info(
                "finale_joined_blocked_by_stale_keyboard",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        except FinaleWriteError:
            callback_answer.text = MainCardTemplates.popup_save_failed_retry()
            logger.exception(
                "finale_joined_write_error",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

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
        callback_answer.text = MainCardTemplates.popup_joined_program_recorded()
        logger.info(
            "finale_joined_saved_via_picker",
            telegram_id=telegram_id,
            contact_id=contact_id,
            joined_date=joined_date.isoformat(),
        )

    @router.callback_query(
        StateFilter(JoinedPickerSG.waiting_date),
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
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        contact_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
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

    return router


__all__ = ["JoinedPickerSG", "create_finale_joined_router"]
