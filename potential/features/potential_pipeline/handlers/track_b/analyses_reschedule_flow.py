"""[📅 Перенести] analyses appointment compound 2-stage flow (Phase S14 Rule 11)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
    normalize_text_input,
)
from libs.i18n import _lang_var
from libs.telegram.calendar import CalendarCallback
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import flow_prompt_text_input
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
)
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    fire_and_forget_sub_analyses_waiting_render,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    SubAnalysesWaitingTemplates,
)
from potential.services.protocols import AnalysesRescheduler, CardFetcher, LLMNormalizer

logger = structlog.get_logger(__name__)


class AnalysesRescheduleSG(StatesGroup):
    waiting_input = State()
    waiting_new_date = State()


def create_analyses_reschedule_router() -> Router:
    config = TextInputLLMConfig(
        states=AnalysesRescheduleSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.WAITING_RESCHEDULE),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=SubAnalysesWaitingTemplates.btn_cancel_step(),
        screen_builder=make_flow_screen_builder(
            context_ru="Перенос анализов",
            context_uz="Tahlillarni ko'chirish",
        ),
    )
    parent = Router(name="analyses_reschedule_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(AnalysesRescheduleSG.waiting_input, F.text)
    @inject
    async def stage1_input(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        if ctx.llm_failed:
            await state.clear()
            card = await card_fetcher.fetch_card(
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
            )
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_analyses_waiting_render(
                bot,
                ctx.telegram_id,
                card=card,
                state=card.track_b,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.update_data(
            reason_short_ru=ctx.short_ru,
            reason_short_uz=ctx.short_uz,
            reason_full_ru=ctx.full_ru,
            reason_full_uz=ctx.full_uz,
        )
        await state.set_state(AnalysesRescheduleSG.waiting_new_date)
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        kb = await calendar.start_calendar()
        kb.inline_keyboard.append(
            [
                styled_button(
                    SubAnalysesWaitingTemplates.btn_cancel_step(),
                    FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                    style="primary",
                ),
            ],
        )
        preview = ctx.short_uz if lang == "uz" else ctx.short_ru
        await edit_message(
            bot,
            chat_id=ctx.telegram_id,
            message_id=ctx.entry_msg_id,
            text=SubAnalysesWaitingTemplates.picker_title_reschedule_with_preview(
                preview
            ),
            reply_markup=kb,
        )

    @parent.callback_query(
        StateFilter(AnalysesRescheduleSG.waiting_input),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage1_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_analyses_waiting_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(AnalysesRescheduleSG.waiting_new_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        rescheduler: FromDishka[AnalysesRescheduler],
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
        assert cb.from_user is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        short_ru = str(data.get("reason_short_ru", ""))
        short_uz = str(data.get("reason_short_uz", ""))
        full_ru = str(data.get("reason_full_ru", ""))
        full_uz = str(data.get("reason_full_uz", ""))

        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev = card.track_b.appointment_event_id
        if prev is None:
            logger.warning(
                "analyses_reschedule_no_active_appointment",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await rescheduler.reschedule_analyses(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            new_appointment_date=chosen.date(),
            short_ru=short_ru,
            short_uz=short_uz,
            full_ru=full_ru,
            full_uz=full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card2,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(AnalysesRescheduleSG.waiting_new_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_analyses_waiting_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["AnalysesRescheduleSG", "create_analyses_reschedule_router"]
