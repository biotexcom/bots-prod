"""[❌ Отменить] one-step TextInputWithLLMFlow from sub-other (Phase S12)."""

from __future__ import annotations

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
    TrackCSub,
    TrackCSubAction,
)
from potential.features.potential_pipeline.handlers.track_c.states import (
    OtherCancelSG,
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
from potential.features.potential_pipeline.render.sub_other import (
    fire_and_forget_sub_other_render,
)
from potential.features.potential_pipeline.templates.track_c import (
    OtherCancelTemplates,
)
from potential.services.protocols import CardFetcher, LLMNormalizer, OtherCanceller

logger = structlog.get_logger(__name__)


def create_other_cancel_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=OtherCancelSG,
        entry_filter=TrackCSub.filter(F.action == TrackCSubAction.OTHER_CANCEL),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=OtherCancelTemplates.btn_cancel(),
        screen_builder=make_flow_screen_builder(
            context_ru="Отменить",
            context_uz="Bekor qilish",
        ),
    )
    parent = Router(name="other_cancel_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(OtherCancelSG.waiting_input, F.text)
    @inject
    async def on_input_save(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        canceller: FromDishka[OtherCanceller],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.track_c.other_event_id
        if prev is None:
            logger.warning(
                "other_cancel_no_active_other",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            await state.clear()
            return
        # S13 sub-scope D: LLM failure → render sub-other with banner.
        if ctx.llm_failed:
            await state.clear()
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_other_render(
                bot,
                ctx.telegram_id,
                card=card,
                state=card.track_c,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.clear()
        await canceller.cancel_other(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            previous_event_id=prev,
            short_ru=ctx.short_ru,
            short_uz=ctx.short_uz,
            original_lang=ctx.original_lang,  # type: ignore[arg-type]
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
            webapp_url=settings.call.webapp_url or "",
        )

    @parent.callback_query(
        StateFilter(OtherCancelSG.waiting_input),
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
        fire_and_forget_sub_other_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_c,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["create_other_cancel_flow_router"]
