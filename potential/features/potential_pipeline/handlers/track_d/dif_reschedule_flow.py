"""[📅 Перенести] DIF compound 2-stage flow: reason text → new date."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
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
from libs.templates.flows import FlowPrompts, flow_prompt_dif
from potential.features.potential_pipeline.callbacks import (
    TrackDSub,
    TrackDSubAction,
)
from potential.features.potential_pipeline.handlers.track_d.states import (
    DifRescheduleSG,
)
from potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
    show_stage2_calendar,
)
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_dif import (
    fire_and_forget_sub_dif_render,
)
from potential.services.protocols import CardFetcher, DifRescheduler, LLMNormalizer

logger = structlog.get_logger(__name__)


def create_dif_reschedule_router() -> Router:
    config = TextInputLLMConfig(
        states=DifRescheduleSG,
        entry_filter=TrackDSub.filter(F.action == TrackDSubAction.DIF_RESC),
        prompt_text=flow_prompt_dif,
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="dif"),
    )
    parent = Router(name="dif_reschedule_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(DifRescheduleSG.waiting_input, F.text)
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
            fire_and_forget_sub_dif_render(
                bot,
                ctx.telegram_id,
                card=card,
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
        await state.set_state(DifRescheduleSG.waiting_date)
        logger.info(
            "dif_reschedule_stage1_saved",
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
        )
        await show_stage2_calendar(
            bot=bot,
            ctx=ctx,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="dif",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            date_prompt=FlowPrompts.date_picker_dif(),
        )

    @parent.callback_query(
        StateFilter(DifRescheduleSG.waiting_input),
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
        contact_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_dif_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )
        logger.info(
            "dif_reschedule_cancelled",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    @parent.callback_query(
        StateFilter(DifRescheduleSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        rescheduler: FromDishka[DifRescheduler],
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
        data = await state.get_data()
        contact_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        telegram_id = cb.from_user.id
        short_ru = str(data.get("reason_short_ru", ""))
        short_uz = str(data.get("reason_short_uz", ""))
        full_ru = str(data.get("reason_full_ru", ""))
        full_uz = str(data.get("reason_full_uz", ""))
        await state.clear()
        await rescheduler.reschedule_dif(
            contact_id=contact_id,
            telegram_id=telegram_id,
            new_date=chosen.date(),
            short_ru=short_ru,
            short_uz=short_uz,
            full_ru=full_ru,
            full_uz=full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card2,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )
        logger.info(
            "dif_rescheduled",
            telegram_id=telegram_id,
            contact_id=contact_id,
            new_date=chosen.date().isoformat(),
        )

    @parent.callback_query(
        StateFilter(DifRescheduleSG.waiting_date),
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
        contact_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_dif_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["DifRescheduleSG", "create_dif_reschedule_router"]
