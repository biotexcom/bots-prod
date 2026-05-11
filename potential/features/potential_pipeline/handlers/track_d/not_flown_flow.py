"""[❌ Не улетела] one-step LLM flow → mark_not_flown (Phase S16c)."""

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
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
    normalize_text_input,
)
from libs.templates.flows import flow_prompt_text_input
from potential.features.potential_pipeline.callbacks import (
    TrackDSub,
    TrackDSubAction,
)
from potential.features.potential_pipeline.handlers.track_d.states import NotFlownSG
from potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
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
from potential.features.potential_pipeline.templates.track_d import SubFinalNewTemplates
from potential.services.protocols import CardFetcher, LLMNormalizer, NotFlownMarker

logger = structlog.get_logger(__name__)


def create_not_flown_router() -> Router:
    config = TextInputLLMConfig(
        states=NotFlownSG,
        entry_filter=TrackDSub.filter(F.action == TrackDSubAction.FLY_SKIP),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=SubFinalNewTemplates.btn_back(),
        screen_builder=make_flow_screen_builder(
            context_ru="Не улетела",
            context_uz="Uchmadi",
        ),
    )
    parent = Router(name="not_flown_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(NotFlownSG.waiting_input, F.text)
    @inject
    async def on_input_save(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        not_flown_marker: FromDishka[NotFlownMarker],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        await state.clear()
        if ctx.llm_failed:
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
        narrowed_lang: Literal["ru", "uz"] = "uz" if ctx.original_lang == "uz" else "ru"
        await not_flown_marker.mark_not_flown(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            short_ru=ctx.short_ru,
            short_uz=ctx.short_uz,
            original_lang=narrowed_lang,
            normalized_by_llm=ctx.normalized_by_llm,
            full_ru=ctx.full_ru,
            full_uz=ctx.full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            ctx.telegram_id,
            card2,
            msg_id=ctx.entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(NotFlownSG.waiting_input),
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
