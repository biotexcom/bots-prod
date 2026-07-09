"""[📅 Продлить] coke text-only flow (direct save after CLI confirmation).

Phase S50 — interactive CLI normalization, then direct save (no calendar).
"""

from __future__ import annotations

import contextlib

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
    make_flow_screen_builder,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.features.potential_pipeline.render.repost import (
    repost_main_card_fresh,
)
from apps.potential.features.potential_pipeline.render.sub_coke import (
    fire_and_forget_sub_coke_render,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.features.potential_pipeline.templates.period_templates import (
    CokeActiveTemplates,
)
from apps.potential.flows.text_input_cli import (
    handle_confirm_callback,
    start_cli_normalization,
)
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import (
    AdvisorContextSource,
    CardFetcher,
    CokeExtender,
)
from libs.core.config import Settings
from libs.core.timezone import business_today
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts, static_prompt

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound)


class CokeExtendSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()


def create_coke_extend_router() -> Router:  # noqa: PLR0915
    config = TextInputLLMConfig(
        states=CokeExtendSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.COKE_EXTEND),
        prompt_text=static_prompt(ActionPrompts.coke_extend_text),
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="coke"),
    )
    parent = Router(name="coke_extend_flow")

    @parent.callback_query(PeriodSub.filter(F.action == PeriodSubAction.COKE_EXTEND))
    @flags.callback_answer(pre=False)
    @inject
    async def guard_extend_limit(
        cb: CallbackQuery,
        callback_data: PeriodSub,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        telegram_id = cb.from_user.id
        contact_id = callback_data.contact_id
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card.coke.extension_count >= 1:
            callback_answer.text = CokeActiveTemplates.popup_extend_limit()
            logger.info(
                "coke_extend_blocked_limit",
                telegram_id=telegram_id,
                contact_id=contact_id,
                extension_count=card.coke.extension_count,
            )
            return
        prompt = ActionPrompts.coke_extend_text()
        header = build_flow_screen_text(card=card, track_context="coke")
        text = f"{header}\n\n{prompt}" if header else prompt
        await state.update_data(
            contact_id=contact_id,
            entry_thread_id=cb.message.message_thread_id or 0,
            entry_msg_id=cb.message.message_id,
        )
        await state.set_state(CokeExtendSG.waiting_input)
        cancel_btn = styled_button(
            FlowPrompts.flow_cancel_label(),
            FlowStepCb(step=FlowStepAction.CANCEL).pack(),
        )
        await edit_message(
            cb.bot,
            chat_id=telegram_id,
            message_id=cb.message.message_id,
            text=text,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[cancel_btn]]),
        )

    parent.include_router(create_text_input_llm_router(config))

    @parent.message(CokeExtendSG.waiting_input, F.text)
    @inject
    async def stage1_input(
        msg: Message,
        state: FSMContext,
        process_manager: FromDishka[NormalizerProcessManager],
        bot: FromDishka[Bot],
        advisor: FromDishka[AdvisorContextSource],
    ) -> None:
        await start_cli_normalization(
            msg,
            state,
            bot,
            process_manager,
            event_context="extend contraceptive course",
            advisor=advisor,
        )

    @parent.callback_query(
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
        StateFilter(CokeExtendSG.waiting_llm_review),
    )
    @inject
    async def stage1_confirm(
        cb: CallbackQuery,
        state: FSMContext,
        process_manager: FromDishka[NormalizerProcessManager],
        card_fetcher: FromDishka[CardFetcher],
        extender: FromDishka[CokeExtender],
        pot_session: FromDishka[RedisPotentialSession],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        ctx = await handle_confirm_callback(cb, state, bot, process_manager)
        if ctx is None:
            return
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.coke.coke_event_id
        if prev is None:
            logger.warning(
                "coke_extend_no_active_coke",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            await state.clear()
            fire_and_forget_card_render(
                bot,
                ctx.telegram_id,
                card,
                msg_id=ctx.entry_msg_id,
                webapp_url=settings.call.webapp_url,
            )
            return
        cli_msg_ids = ctx.cli_msg_ids
        entry_msg_id = ctx.entry_msg_id
        await state.clear()
        await extender.extend_coke(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            previous_event_id=prev,
            new_start_date=business_today(),
            full_ru=ctx.full_ru,
            full_uz=ctx.full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        # Bug #1: re-post the card as a fresh bottom message. The helper deletes
        # the old card (entry_msg_id) + the CLI clutter itself, sends the card
        # anew, and persists the new main_msg_id for all later navigation.
        await repost_main_card_fresh(
            bot,
            pot_session,
            telegram_id=ctx.telegram_id,
            card=card2,
            old_msg_id=entry_msg_id,
            clutter_msg_ids=cli_msg_ids,
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(
            CokeExtendSG.waiting_input,
            CokeExtendSG.waiting_llm_review,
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
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        logger.info(
            "normalizer_cancelled",
            tid=telegram_id,
            contact_id=entity_id,
            correction_count=int(data.get("correction_count", 0)),
        )
        await state.set_state(None)
        if cli_msg_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, cli_msg_ids)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_coke_render(
            bot,
            telegram_id,
            card=card,
            state=card.coke,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["CokeExtendSG", "create_coke_extend_router"]
