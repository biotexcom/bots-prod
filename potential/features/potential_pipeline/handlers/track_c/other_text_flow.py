"""[💭 Другое] compound 2-stage flow: text + LLM → calendar end_date.

Phase S12 — one-step semantics for stage 1.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
    normalize_text_input,
)
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from libs.templates.flows import flow_prompt_text_input
from potential.features.potential_pipeline.handlers.track_c.states import (
    OtherFlowSG,
)
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.templates.track_c import (
    OtherFlowTemplates,
)
from potential.services.protocols import CardFetcher, LLMNormalizer

logger = structlog.get_logger(__name__)


class _NeverEntry(Filter):
    """Entry happens via `enter_other_flow`, never via a filter."""

    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


def _kb_cancel_only_btn() -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=OtherFlowTemplates.btn_cancel(),
        callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
    )


async def enter_other_flow(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
) -> None:
    """Switch the main message into the prompt-for-reason text input."""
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

    # S13 sub-scope E — unified text-input prompt for all 9 LLM flows.
    # Trainee's context is implicit from the button she just tapped (PotCard
    # → Track C entry); a per-flow personalized prompt would diverge UX
    # across the 9 entry surfaces.
    text = await flow_prompt_text_input(telegram_id, contact_id, _lang_var.get())
    from aiogram.types import InlineKeyboardMarkup

    kb = InlineKeyboardMarkup(inline_keyboard=[[_kb_cancel_only_btn()]])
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


def create_other_text_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=OtherFlowSG,
        entry_filter=_NeverEntry(),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=OtherFlowTemplates.btn_cancel(),
        # Phase S11 — Track C ENTRY uses the ≤20-char short variant.
        llm_method="short",
    )
    parent = Router(name="other_text_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(OtherFlowSG.waiting_input, F.text)
    @inject
    async def stage1_input(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm, llm_method="short")
        # S13 sub-scope D: LLM failure → render main card with banner; abort
        # the stage 2 calendar transition. (Track C entry source surface = main
        # card per other-flow.md exception.)
        if ctx.llm_failed:
            await state.clear()
            card = await card_fetcher.fetch_card(
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
            )
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_card_render(
                bot,
                ctx.telegram_id,
                card,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        # Stage 1 stash → stage 2 reads via FSM keys.
        await state.update_data(
            short_ru=ctx.short_ru,
            short_uz=ctx.short_uz,
            full_ru=ctx.full_ru,
            full_uz=ctx.full_uz,
            description_lang=ctx.original_lang,
            description_normalized=ctx.normalized_by_llm,
        )
        await state.set_state(OtherFlowSG.waiting_end_date)

        lang = _lang_var.get()
        calendar = build_calendar(lang)
        kb = await calendar.start_calendar()
        kb.inline_keyboard.append([_kb_cancel_only_btn()])
        description_preview = ctx.short_uz if lang == "uz" else ctx.short_ru
        await edit_message(
            bot,
            chat_id=ctx.telegram_id,
            message_id=ctx.entry_msg_id,
            text=OtherFlowTemplates.calendar_title(description_preview),
            reply_markup=kb,
        )

    @parent.callback_query(
        StateFilter(OtherFlowSG.waiting_input),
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
