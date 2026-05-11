"""[❌ Не лечилась] TextInputWithLLMFlow from sub-treatment (not_treated).

Phase S12 — one-step save.
"""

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
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
    normalize_text_input,
)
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
from potential.features.potential_pipeline.render.sub_treatment import (
    fire_and_forget_sub_treatment_render,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    TreatmentCancelTemplates,
)
from potential.services.protocols import (
    CardFetcher,
    LLMNormalizer,
    TreatmentCanceller,
)

logger = structlog.get_logger(__name__)


class TreatmentCancelSG(StatesGroup):
    waiting_input = State()


def create_treatment_cancel_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=TreatmentCancelSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.TREATMENT_CANCEL),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=TreatmentCancelTemplates.btn_cancel(),
        screen_builder=make_flow_screen_builder(
            context_ru="Не лечилась",
            context_uz="Davolanmadi",
        ),
    )
    parent = Router(name="treatment_cancel_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(TreatmentCancelSG.waiting_input, F.text)
    @inject
    async def on_input_save(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        canceller: FromDishka[TreatmentCanceller],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.track_b.treatment_event_id
        if prev is None:
            logger.warning(
                "treatment_cancel_no_active_treatment",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            await state.clear()
            return
        # S13 sub-scope D: LLM failure → render sub-treatment with banner.
        if ctx.llm_failed:
            await state.clear()
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_treatment_render(
                bot,
                ctx.telegram_id,
                card=card,
                state=card.track_b,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.clear()
        await canceller.cancel_treatment_not_treated(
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
        StateFilter(TreatmentCancelSG.waiting_input),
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
        fire_and_forget_sub_treatment_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["TreatmentCancelSG", "create_treatment_cancel_flow_router"]
