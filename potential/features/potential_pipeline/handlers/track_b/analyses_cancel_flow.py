"""[❌ Не пришла] TextInputWithLLMFlow from sub-analyses-waiting (no_show)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    build_save_context,
    create_text_input_llm_router,
)
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    fire_and_forget_sub_analyses_waiting_render,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    AnalysesCancelTemplates,
)
from potential.services.protocols import AnalysesNoShowCanceller, CardFetcher

logger = structlog.get_logger(__name__)


class AnalysesCancelSG(StatesGroup):
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return AnalysesCancelTemplates.prompt()


async def _confirm(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return AnalysesCancelTemplates.confirm(original=original, normalized=normalized)


async def _manual(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return AnalysesCancelTemplates.manual_prompt()


async def _llm_failed(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang, normalized
    return AnalysesCancelTemplates.llm_failed(original=original)


def create_analyses_cancel_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=AnalysesCancelSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.WAITING_NO_SHOW),
        prompt_text=_prompt,
        confirm_text=_confirm,
        manual_prompt_text=_manual,
        llm_failed_text=_llm_failed,
        btn_save_label=AnalysesCancelTemplates.btn_save(),
        btn_edit_label=AnalysesCancelTemplates.btn_edit(),
        btn_cancel_label=AnalysesCancelTemplates.btn_cancel(),
    )
    parent = Router(name="analyses_cancel_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.callback_query(
        StateFilter(
            AnalysesCancelSG.waiting_confirm,
            AnalysesCancelSG.waiting_manual_confirm,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    @inject
    async def on_save(
        cb: CallbackQuery,
        state: FSMContext,
        canceller: FromDishka[AnalysesNoShowCanceller],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await build_save_context(cb, state)
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.track_b.appointment_event_id
        if prev is None:
            logger.warning(
                "analyses_cancel_no_active_appointment",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            await state.clear()
            return
        # Clear FSM before the write so a retried click doesn't double-save.
        await state.clear()
        await canceller.cancel_analyses_no_show(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            previous_event_id=prev,
            reason_ru=ctx.reason_ru,
            reason_uz=ctx.reason_uz,
            original_lang=ctx.original_lang,
            normalized_by_llm=ctx.normalized_by_llm,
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
        # Preserve FSM data so the sub-card re-render reads contact_id.
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_analyses_waiting_render(
            bot,
            telegram_id,
            contact=card.contact,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["AnalysesCancelSG", "create_analyses_cancel_flow_router"]
