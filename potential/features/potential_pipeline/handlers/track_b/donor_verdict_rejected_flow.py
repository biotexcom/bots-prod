"""[❌ Не подходит] TextInputWithLLMFlow → donor verdict rejected.

Writes ANALYSIS_DONOR_RESULT(verdict='rejected'). Parallel structure to
verdict_rejected_flow.py but targets the donor sub-card.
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

from libs.common.time import business_today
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
from potential.features.potential_pipeline.render.sub_donor_verdict import (
    fire_and_forget_sub_donor_verdict_render,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    DonorVerdictRejectedTemplates,
)
from potential.services.protocols import (
    CardFetcher,
    DonorVerdictRecorder,
    LLMNormalizer,
)

logger = structlog.get_logger(__name__)


class DonorVerdictRejectedSG(StatesGroup):
    waiting_input = State()


def create_donor_verdict_rejected_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=DonorVerdictRejectedSG,
        entry_filter=TrackBSub.filter(
            F.action == TrackBSubAction.DONOR_REJECTED,
        ),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=DonorVerdictRejectedTemplates.btn_cancel(),
        screen_builder=make_flow_screen_builder(
            context_ru="Не подходит",
            context_uz="Mos emas",
        ),
    )
    parent = Router(name="donor_verdict_rejected_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(DonorVerdictRejectedSG.waiting_input, F.text)
    @inject
    async def on_input_save(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        recorder: FromDishka[DonorVerdictRecorder],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.track_b.analysis_result_event_id
        if prev is None:
            logger.warning(
                "donor_verdict_rejected_no_analysis_result",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            await state.clear()
            fire_and_forget_sub_donor_verdict_render(
                bot,
                ctx.telegram_id,
                card=card,
                state=card.track_b,
                msg_id=ctx.entry_msg_id,
            )
            return
        if ctx.llm_failed:
            await state.clear()
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_donor_verdict_render(
                bot,
                ctx.telegram_id,
                card=card,
                state=card.track_b,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.clear()
        donor_expected_at = card.track_b.donor_verdict_at or business_today()
        await recorder.record_donor_verdict(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            previous_event_id=prev,
            verdict="rejected",
            donor_expected_at=donor_expected_at,
            short_ru=ctx.short_ru,
            short_uz=ctx.short_uz,
            original_lang=ctx.original_lang,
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
        logger.info(
            "donor_verdict_rejected_saved",
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
            previous_event_id=prev,
        )

    @parent.callback_query(
        StateFilter(DonorVerdictRejectedSG.waiting_input),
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
        fire_and_forget_sub_donor_verdict_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=entry_msg_id,
        )
        logger.info(
            "donor_verdict_rejected_cancelled",
            telegram_id=telegram_id,
            contact_id=entity_id,
        )

    return parent


__all__ = ["DonorVerdictRejectedSG", "create_donor_verdict_rejected_flow_router"]
