"""TextInputWithLLMFlow for [🏁❌ Не попала в программу] (Phase S6 Phase 7).

Consumer of `libs/flows/text_input_llm.py` per `handlers.md §38`. Writes a
single `CONTACT_NOT_JOINED_PROGRAM` event via `NotJoinedMarker.mark_not_joined_program`
on SAVE — `contacts.status` is NOT modified (per `final-flow.md` Ветка B);
`compute_card_mode` flips the card to Mode 5 on the next render.

Entry: `FinalSub.filter(F.action == FinalSubAction.NOT_JOINED)` from the Финал
sub-card (Phase 6 introduces the sub-card render). Sub-card buttons carry
`contact_id` directly per PM-S6-0b — the flow's `_on_entry` reads it from the
unpacked callback_data and seeds FSM data, so a fresh SAVE that called
`state.clear()` does not leave inner steps without a `contact_id`.

CANCEL: per `final-flow.md` Ветка B Шаг 2, `[◀ Отмена]` returns to "Шаг 1"
(the finale sub-card). Re-renders via `fire_and_forget_sub_finale_render`
(Phase 6) — same pattern as `period_cancel_flow.on_cancel` re-rendering
the sub-period card.
"""

from __future__ import annotations

from typing import Literal

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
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
from potential.errors import FinalePreconditionsNotMet, FinaleWriteError
from potential.features.potential_pipeline.callbacks import (
    FinalSub,
    FinalSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    render_main_card,
)
from potential.features.potential_pipeline.render.sub_finale import (
    fire_and_forget_sub_finale_render,
)
from potential.features.potential_pipeline.templates.finale_not_joined import (
    FinaleNotJoinedTemplates,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.services.protocols import CardFetcher, NotJoinedMarker

logger = structlog.get_logger(__name__)


class FinaleNotJoinedSG(StatesGroup):
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return FinaleNotJoinedTemplates.prompt()


async def _confirm(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return FinaleNotJoinedTemplates.confirm(original=original, normalized=normalized)


async def _manual(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return FinaleNotJoinedTemplates.manual_prompt()


async def _llm_failed(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang, normalized
    return FinaleNotJoinedTemplates.llm_failed(original=original)


def create_finale_not_joined_router() -> Router:
    """Build the parent router for the not-joined flow (FSM + SAVE/CANCEL)."""
    config = TextInputLLMConfig(
        states=FinaleNotJoinedSG,
        entry_filter=FinalSub.filter(F.action == FinalSubAction.NOT_JOINED),
        prompt_text=_prompt,
        confirm_text=_confirm,
        manual_prompt_text=_manual,
        llm_failed_text=_llm_failed,
        btn_save_label=FinaleNotJoinedTemplates.btn_save(),
        btn_edit_label=FinaleNotJoinedTemplates.btn_edit(),
        btn_cancel_label=FinaleNotJoinedTemplates.btn_cancel(),
    )
    parent = Router(name="finale_not_joined_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.callback_query(
        StateFilter(
            FinaleNotJoinedSG.waiting_confirm,
            FinaleNotJoinedSG.waiting_manual_confirm,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_save(
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        service: FromDishka[NotJoinedMarker],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        ctx = await build_save_context(cb, state)
        # PM-S3-4: clear FSM BEFORE business logic so an idempotent retry of
        # the SAVE click doesn't double-write the event. Single-append below
        # has no transactional rollback to worry about.
        await state.clear()
        narrowed_lang: Literal["ru", "uz"] = (
            "uz" if ctx.original_lang == "uz" else "ru"
        )
        try:
            await service.mark_not_joined_program(
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
                reason_ru=ctx.reason_ru,
                reason_uz=ctx.reason_uz,
                original_lang=narrowed_lang,
                normalized_by_llm=ctx.normalized_by_llm,
            )
        except FinalePreconditionsNotMet:
            # Stale-keyboard double-tap: terminal event already written.
            # Treat as success — no toast needed; just re-render the card so
            # the trainee sees Mode 5 (NOT_JOINED).
            logger.info(
                "contact_not_joined_program_already_finalized",
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
            )
            # Fall through to re-fetch + render below (bypass the early return).
        except FinaleWriteError as e:
            logger.exception(
                "contact_not_joined_program_save_failed",
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
                error=type(e).__name__,
            )
            callback_answer.text = MainCardTemplates.popup_save_failed_retry()
            return
        # Re-fetch card -- compute_card_mode now flips to NOT_JOINED.
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        await render_main_card(
            bot,
            ctx.telegram_id,
            card,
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
        # PM-S4-3: set_state(None) preserves FSM data so we can still read
        # `contact_id` + `entry_msg_id` for the re-render. Per final-flow.md
        # Ветка B Шаг 2, CANCEL returns to Шаг 1 (the finale sub-card),
        # rendered via Phase 6's `fire_and_forget_sub_finale_render`.
        assert cb.from_user is not None
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        telegram_id = cb.from_user.id
        await state.set_state(None)
        if entity_id == 0 or entry_msg_id == 0:
            logger.warning(
                "finale_not_joined_cancel_missing_fsm_data",
                telegram_id=telegram_id,
            )
            return
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_finale_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["FinaleNotJoinedSG", "create_finale_not_joined_router"]
