"""[💭 Другое] compound 2-stage flow: text + LLM -> calendar end_date.

Stage 1: TextInputWithLLMFlow collects free-text reason (LLM-normalized).
  on_save stores description_ru/uz/lang/normalized in FSM data + transitions
  to `OtherFlowSG.waiting_end_date` + edits message to a calendar.
  Stage 1 SAVE writes ZERO DB events (PM-S3 partial-flow safety).
  on_cancel restores main card.

Stage 2 lives in `other_end_date_picker.py` (calendar pick + transactional
write). Stage 1 + stage 2 share `OtherFlowSG`; stage 2's CANCEL handler
also writes to the same parent router.

Entry: `enter_other_flow(cb, state, contact_id)` is called from
`track_c.dispatcher.handle_other_entry` for EMPTY/CLOSED_* track states.
A `_NeverEntry()` filter is set on the inner `create_text_input_llm_router`
so the libs/flows entry handler never fires; we control entry manually.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    build_save_context,
    create_text_input_llm_router,
)
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.handlers.track_c.states import (
    OtherFlowSG,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.templates.track_c import (
    OtherFlowTemplates,
)
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


class _NeverEntry(Filter):
    """Entry happens via `enter_other_flow`, never via a filter."""

    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


def _kb_cancel_only() -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=OtherFlowTemplates.btn_cancel(),
        callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
    )


async def enter_other_flow(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
) -> None:
    """Switch the main message into the prompt-for-reason text input.

    Called by the PotCard.OTHER dispatcher for EMPTY/CLOSED_* states.
    Writes `contact_id` to FSM (downstream libs/flows steps depend on it),
    sets `OtherFlowSG.waiting_input`, edits the message to the prompt with
    a single `[◀ Отмена]` row.
    """
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id

    thread_id = getattr(callback.message, "message_thread_id", None) or 0
    await state.update_data(
        contact_id=contact_id,
        entry_thread_id=thread_id,
        entry_msg_id=callback.message.message_id,
    )
    await state.set_state(OtherFlowSG.waiting_input)

    lang = _lang_var.get()
    text = OtherFlowTemplates.prompt_text(telegram_id, contact_id, lang)
    from aiogram.types import InlineKeyboardMarkup

    kb = InlineKeyboardMarkup(inline_keyboard=[[_kb_cancel_only()]])
    await edit_message(
        callback.bot,
        chat_id=telegram_id,
        message_id=callback.message.message_id,
        text=text,
        reply_markup=kb,
    )
    logger.info(
        "other_flow_entered",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    return OtherFlowTemplates.prompt_text(telegram_id, entity_id, lang)


async def _confirm(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    return OtherFlowTemplates.confirm_text(
        telegram_id,
        entity_id,
        lang,
        original=original,
        normalized=normalized,
    )


async def _manual(telegram_id: int, entity_id: int, lang: str) -> str:
    return OtherFlowTemplates.manual_prompt_text(telegram_id, entity_id, lang)


async def _llm_failed(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    return OtherFlowTemplates.llm_failed_text(
        telegram_id,
        entity_id,
        lang,
        original=original,
        normalized=normalized,
    )


def create_other_text_flow_router() -> Router:
    """FSM constructor + @inject SAVE (stage 1) + @inject CANCEL.

    Stage 1 SAVE: stores normalized fields + transitions to
    `waiting_end_date` + emits a calendar. ZERO DB events at this stage --
    only stage 2 (calendar pick) commits the cycle.
    """
    config = TextInputLLMConfig(
        states=OtherFlowSG,
        entry_filter=_NeverEntry(),
        prompt_text=_prompt,
        confirm_text=_confirm,
        manual_prompt_text=_manual,
        llm_failed_text=_llm_failed,
        btn_save_label=OtherFlowTemplates.btn_save(),
        btn_edit_label=OtherFlowTemplates.btn_edit(),
        btn_cancel_label=OtherFlowTemplates.btn_cancel(),
        # Phase S11 — Track C ENTRY uses the ≤20-char short variant so
        # list rendering shows compact summaries (PM-S11-2).
        llm_method="short",
    )
    parent = Router(name="other_text_flow")
    parent.include_router(create_text_input_llm_router(config))

    # ===== Stage 1 SAVE -- store description + transition to waiting_end_date =====

    @parent.callback_query(
        StateFilter(
            OtherFlowSG.waiting_confirm,
            OtherFlowSG.waiting_manual_confirm,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    @inject
    async def stage1_save(
        cb: CallbackQuery,
        state: FSMContext,
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await build_save_context(cb, state)
        # Stash normalized fields under FSM keys distinct from libs/flows defaults
        # so a subsequent text-input flow on the same FSM (unlikely but defensive)
        # would not collide.
        await state.update_data(
            description_ru=ctx.reason_ru,
            description_uz=ctx.reason_uz,
            description_lang=ctx.original_lang,
            description_normalized=ctx.normalized_by_llm,
        )
        await state.set_state(OtherFlowSG.waiting_end_date)

        lang = _lang_var.get()
        calendar = build_calendar(lang)
        kb = await calendar.start_calendar()
        kb.inline_keyboard.append(
            [
                InlineKeyboardButton(
                    text=OtherFlowTemplates.btn_cancel(),
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        )
        description_preview = ctx.reason_uz if lang == "uz" else ctx.reason_ru
        await edit_message(
            bot,
            chat_id=ctx.telegram_id,
            message_id=ctx.entry_msg_id,
            text=OtherFlowTemplates.calendar_title(description_preview),
            reply_markup=kb,
        )
        logger.info(
            "other_flow_stage1_saved",
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
        )

    # ===== Stage 1 CANCEL on text-input states -> restore main card =====

    @parent.callback_query(
        StateFilter(
            OtherFlowSG.waiting_input,
            OtherFlowSG.waiting_confirm,
            OtherFlowSG.waiting_manual,
            OtherFlowSG.waiting_manual_confirm,
        ),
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
        # PM-S4-3 / handlers.md §38: preserve FSM data on cancel.
        await state.set_state(None)
        if entity_id == 0 or entry_msg_id == 0:
            logger.warning(
                "other_flow_stage1_cancel_missing_fsm",
                telegram_id=telegram_id,
            )
            return
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["create_other_text_flow_router", "enter_other_flow"]
