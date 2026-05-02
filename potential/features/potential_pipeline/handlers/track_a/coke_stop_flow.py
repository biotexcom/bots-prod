"""TextInputWithLLMFlow for [❌ Перестала пить] from sub-coke (stopped_coke).

Phase S12 — one-step save.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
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
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_coke import (
    fire_and_forget_sub_coke_render,
)
from potential.features.potential_pipeline.templates.period_templates import (
    CokeStopTemplates,
)
from potential.services.protocols import CardFetcher, CokeStopper, LLMNormalizer

logger = structlog.get_logger(__name__)


class CokeStopSG(StatesGroup):
    waiting_input = State()


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return CokeStopTemplates.prompt()


def create_coke_stop_router() -> Router:
    config = TextInputLLMConfig(
        states=CokeStopSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.COKE_STOP),
        prompt_text=_prompt,
        btn_cancel_label=CokeStopTemplates.btn_cancel(),
    )
    parent = Router(name="coke_stop_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(CokeStopSG.waiting_input, F.text)
    @inject
    async def on_input_save(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        stopper: FromDishka[CokeStopper],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.track_a.coke_event_id
        if prev is None:
            logger.warning(
                "coke_stop_no_active_coke",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            await state.clear()
            return
        # S13 sub-scope D: LLM failure → render sub-coke with banner; no event written.
        if ctx.llm_failed:
            await state.clear()
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_coke_render(
                bot,
                ctx.telegram_id,
                contact=card.contact,
                state=card.track_a,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.clear()
        await stopper.stop_coke(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            previous_event_id=prev,
            reason_ru=ctx.short_ru,
            reason_uz=ctx.short_uz,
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

    @parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))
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
        fire_and_forget_sub_coke_render(
            bot,
            telegram_id,
            contact=card.contact,
            state=card.track_a,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["CokeStopSG", "create_coke_stop_router"]
