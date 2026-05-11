"""TextInputWithLLMFlow for [❌ Отменить] from sub-period (period_cancelled).

Phase S12 — one-step save. Trainee text → LLM → cancel_waiting_period in one
trip; no confirm screen, no edit/manual fallback.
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

from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
    normalize_text_input,
)
from libs.templates.flows import flow_prompt_text_input
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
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
from potential.features.potential_pipeline.render.sub_period import (
    fire_and_forget_sub_period_render,
)
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodCancelTemplates,
)
from potential.services.protocols import (
    CardFetcher,
    LLMNormalizer,
    PeriodCanceller,
)

logger = structlog.get_logger(__name__)


class PeriodCancelSG(StatesGroup):
    waiting_input = State()


def create_period_cancel_router() -> Router:
    config = TextInputLLMConfig(
        states=PeriodCancelSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.WAITING_CANCEL),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=PeriodCancelTemplates.btn_cancel(),
        screen_builder=make_flow_screen_builder(
            context_ru="Не начались",
            context_uz="Boshlanmadi",
        ),
    )
    parent = Router(name="period_cancel_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(PeriodCancelSG.waiting_input, F.text)
    @inject
    async def on_input_save(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        canceller: FromDishka[PeriodCanceller],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.track_a.waiting_event_id
        if prev is None:
            logger.warning(
                "period_cancel_no_active_waiting",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            await state.clear()
            return
        # S13 sub-scope D: LLM failure → render source surface (sub-period) with
        # category-scoped banner; no event written, trainee re-enters the flow.
        if ctx.llm_failed:
            await state.clear()
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_period_render(
                bot,
                ctx.telegram_id,
                card=card,
                state=card.track_a,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.clear()
        await canceller.cancel_waiting_period(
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
        )

    @parent.callback_query(
        StateFilter(PeriodCancelSG.waiting_input),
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
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        telegram_id = cb.from_user.id
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_period_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_a,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["PeriodCancelSG", "create_period_cancel_router"]
