"""[❌ Отменить] TextInputWithLLMFlow from sub-other (Phase S6 Phase 4)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    build_save_context,
    create_text_input_llm_router,
)
from potential.features.potential_pipeline.callbacks import (
    TrackCSub,
    TrackCSubAction,
)
from potential.features.potential_pipeline.handlers.track_c.states import (
    OtherCancelSG,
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
from potential.services.protocols import CardFetcher, OtherCanceller

logger = structlog.get_logger(__name__)


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return OtherCancelTemplates.prompt()


async def _confirm(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return OtherCancelTemplates.confirm(original=original, normalized=normalized)


async def _manual(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return OtherCancelTemplates.manual_prompt()


async def _llm_failed(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang, normalized
    return OtherCancelTemplates.llm_failed(original=original)


def create_other_cancel_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=OtherCancelSG,
        entry_filter=TrackCSub.filter(F.action == TrackCSubAction.OTHER_CANCEL),
        prompt_text=_prompt,
        confirm_text=_confirm,
        manual_prompt_text=_manual,
        llm_failed_text=_llm_failed,
        btn_save_label=OtherCancelTemplates.btn_save(),
        btn_edit_label=OtherCancelTemplates.btn_edit(),
        btn_cancel_label=OtherCancelTemplates.btn_cancel(),
    )
    parent = Router(name="other_cancel_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.callback_query(
        StateFilter(
            OtherCancelSG.waiting_confirm,
            OtherCancelSG.waiting_manual_confirm,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    @inject
    async def on_save(
        cb: CallbackQuery,
        state: FSMContext,
        canceller: FromDishka[OtherCanceller],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        ctx = await build_save_context(cb, state)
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
        # PM-S3-4: clear FSM before business logic.
        await state.clear()
        await canceller.cancel_other(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            previous_event_id=prev,
            reason_ru=ctx.reason_ru,
            reason_uz=ctx.reason_uz,
            original_lang=ctx.original_lang,
            normalized_by_llm=ctx.normalized_by_llm,
        )
        logger.info(
            "other_cancelled_committed",
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
            previous_event_id=prev,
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
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        # PM-S4-3 / handlers.md §38: preserve FSM data on cancel.
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_other_render(
            bot,
            telegram_id,
            contact_id=card.contact.id,
            contact_name=card.contact.name or "",
            state=card.track_c,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["create_other_cancel_flow_router"]
