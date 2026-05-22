"""[❌ Не улетела] compound 2-stage flow: reason text → not_flown date (Bug 7)."""

from __future__ import annotations

from typing import Literal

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
from libs.templates.flows import FlowPrompts, flow_prompt_flight
from potential.features.potential_pipeline.callbacks import (
    TrackDSub,
    TrackDSubAction,
)
from potential.features.potential_pipeline.handlers.track_d.states import NotFlownSG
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
from potential.features.potential_pipeline.render.sub_final_new import (
    fire_and_forget_sub_final_new_render,
)
from potential.services.protocols import CardFetcher, LLMNormalizer, NotFlownMarker

logger = structlog.get_logger(__name__)


def create_not_flown_router() -> Router:
    config = TextInputLLMConfig(
        states=NotFlownSG,
        entry_filter=TrackDSub.filter(F.action == TrackDSubAction.FLY_SKIP),
        prompt_text=flow_prompt_flight,
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="flight"),
    )
    parent = Router(name="not_flown_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(NotFlownSG.waiting_input, F.text)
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
            fire_and_forget_sub_final_new_render(
                bot,
                ctx.telegram_id,
                card=card,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.update_data(
            nf_short_ru=ctx.short_ru,
            nf_short_uz=ctx.short_uz,
            nf_full_ru=ctx.full_ru,
            nf_full_uz=ctx.full_uz,
        )
        await state.set_state(NotFlownSG.waiting_not_flown_date)
        await show_stage2_calendar(
            bot=bot,
            ctx=ctx,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="flight",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            date_prompt=FlowPrompts.date_picker_flight(),
        )

    @parent.callback_query(
        StateFilter(NotFlownSG.waiting_input),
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
        fire_and_forget_sub_final_new_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(NotFlownSG.waiting_not_flown_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        not_flown_marker: FromDishka[NotFlownMarker],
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
        short_ru = str(data.get("nf_short_ru", ""))
        short_uz = str(data.get("nf_short_uz", ""))
        full_ru = str(data.get("nf_full_ru", ""))
        full_uz = str(data.get("nf_full_uz", ""))
        await state.clear()
        narrowed_lang: Literal["ru", "uz"] = "uz" if lang == "uz" else "ru"
        await not_flown_marker.mark_not_flown(
            contact_id=contact_id,
            telegram_id=telegram_id,
            short_ru=short_ru,
            short_uz=short_uz,
            original_lang=narrowed_lang,
            normalized_by_llm=True,
            not_flown_date=chosen.date(),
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
            "not_flown_saved",
            telegram_id=telegram_id,
            contact_id=contact_id,
            not_flown_date=chosen.date().isoformat(),
        )

    @parent.callback_query(
        StateFilter(NotFlownSG.waiting_not_flown_date),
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
        fire_and_forget_sub_final_new_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["NotFlownSG", "create_not_flown_router"]
