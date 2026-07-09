"""[💭 Другое] compound 2-stage flow: CLI normalization → calendar end_date."""

from __future__ import annotations

import contextlib

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.handlers.track_c.states import (
    OtherFlowSG,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
    make_flow_screen_builder,
    show_stage2_calendar,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.features.potential_pipeline.render.repost import (
    repost_main_card_fresh,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.features.potential_pipeline.templates.track_c import (
    OtherFlowTemplates,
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
    OtherSaver,
)
from libs.core.config import Settings
from libs.core.i18n import _lang_var
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from libs.telegram.calendar import CalendarCallback
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts, static_prompt

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound)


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

    prompt = ActionPrompts.other_describe_text()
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


def create_other_text_flow_router() -> Router:  # noqa: C901, PLR0915
    config = TextInputLLMConfig(
        states=OtherFlowSG,
        entry_filter=_NeverEntry(),
        prompt_text=static_prompt(ActionPrompts.other_describe_text),
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="other"),
    )
    parent = Router(name="other_text_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(OtherFlowSG.waiting_input, F.text)
    @inject
    async def stage1_input(
        msg: Message,
        state: FSMContext,
        process_manager: FromDishka[NormalizerProcessManager],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
        advisor: FromDishka[AdvisorContextSource],
    ) -> None:
        await start_cli_normalization(
            msg,
            state,
            bot,
            process_manager,
            event_context="other blocker — what prevents the program",
            advisor=advisor,
        )

    @parent.callback_query(
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
        StateFilter(OtherFlowSG.waiting_llm_review),
    )
    @inject
    async def stage1_confirm(
        cb: CallbackQuery,
        state: FSMContext,
        process_manager: FromDishka[NormalizerProcessManager],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await handle_confirm_callback(cb, state, bot, process_manager)
        if ctx is None:
            return
        await state.update_data(
            full_ru=ctx.full_ru,
            full_uz=ctx.full_uz,
        )
        await state.set_state(OtherFlowSG.waiting_end_date)
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="other",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
            title_text=ActionPrompts.other_until_date(),
        )
        if calendar_msg:
            await state.update_data(calendar_msg_id=calendar_msg.message_id)

    @parent.callback_query(
        StateFilter(
            OtherFlowSG.waiting_input,
            OtherFlowSG.waiting_llm_review,
        ),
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
        contact_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        logger.info(
            "normalizer_cancelled",
            tid=telegram_id,
            contact_id=contact_id,
            correction_count=int(data.get("correction_count", 0)),
        )
        await state.set_state(None)
        if cli_msg_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, cli_msg_ids)
        if contact_id == 0 or entry_msg_id == 0:
            logger.warning(
                "other_flow_stage1_cancel_missing_fsm",
                telegram_id=telegram_id,
            )
            return
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(OtherFlowSG.waiting_end_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        saver: FromDishka[OtherSaver],
        card_fetcher: FromDishka[CardFetcher],
        pot_session: FromDishka[RedisPotentialSession],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen is not None
        assert cb.from_user is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        calendar_msg_id = int(data.get("calendar_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        full_ru = str(data.get("full_ru", ""))
        full_uz = str(data.get("full_uz", ""))
        await state.clear()
        await saver.save_waiting_other(
            contact_id=entity_id,
            telegram_id=telegram_id,
            original_lang="uz" if lang == "uz" else "ru",
            normalized_by_llm=True,
            end_date=chosen.date(),
            full_ru=full_ru,
            full_uz=full_uz,
        )
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        # Bug #1: re-post the card fresh (deletes old card + calendar + CLI).
        await repost_main_card_fresh(
            bot,
            pot_session,
            telegram_id=telegram_id,
            card=card,
            old_msg_id=entry_msg_id,
            clutter_msg_ids=[i for i in [calendar_msg_id, *cli_msg_ids] if i],
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(OtherFlowSG.waiting_end_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel(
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
        calendar_msg_id = int(data.get("calendar_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        await state.set_state(None)
        delete_ids = [i for i in [calendar_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, delete_ids)
        if entity_id == 0 or entry_msg_id == 0:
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
