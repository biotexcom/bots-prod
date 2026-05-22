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

from libs.config import Settings
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
    normalize_text_input,
)
from libs.i18n import _lang_var
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts, flow_prompt_other
from potential.features.potential_pipeline.handlers.track_c.states import (
    OtherFlowSG,
)
from potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
    make_flow_screen_builder,
    show_stage2_calendar,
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
    return styled_button(
        OtherFlowTemplates.btn_cancel(),
        FlowStepCb(step=FlowStepAction.CANCEL).pack(),
        style="primary",
    )


async def enter_other_flow(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    card_fetcher: CardFetcher | None = None,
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

    prompt = FlowPrompts.text_input()
    if card_fetcher:
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        header_block = build_flow_screen_text(card=card)
        text = f"{header_block}\n\n{prompt}"
    else:
        text = prompt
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
        prompt_text=flow_prompt_other,
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        llm_method="short",
        screen_builder=make_flow_screen_builder(),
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
        settings: FromDishka[Settings],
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
                webapp_url=settings.call.webapp_url,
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
        await show_stage2_calendar(
            bot=bot,
            ctx=ctx,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            date_prompt=FlowPrompts.date_picker_other(),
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
        settings: FromDishka[Settings],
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
            webapp_url=settings.call.webapp_url,
        )

    return parent


__all__ = ["create_other_text_flow_router", "enter_other_flow"]
