"""[❌ Не улетела] compound 2-stage flow: reason text → not_flown date (Bug 7)."""

from __future__ import annotations

import contextlib
from typing import Literal

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.callbacks import (
    TrackDSub,
    TrackDSubAction,
)
from apps.potential.features.potential_pipeline.handlers.track_d.states import (
    NotFlownSG,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
    show_stage2_calendar,
)
from apps.potential.features.potential_pipeline.render.repost import (
    repost_main_card_fresh,
)
from apps.potential.features.potential_pipeline.render.sub_final_new import (
    fire_and_forget_sub_final_new_render,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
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
    NotFlownMarker,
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
from libs.templates.flows import FlowPrompts, static_prompt

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound)


def create_not_flown_router() -> Router:  # noqa: C901, PLR0915
    config = TextInputLLMConfig(
        states=NotFlownSG,
        entry_filter=TrackDSub.filter(F.action == TrackDSubAction.FLY_SKIP),
        prompt_text=static_prompt(ActionPrompts.not_flown_text),
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="flight"),
    )
    parent = Router(name="not_flown_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(NotFlownSG.waiting_input, F.text)
    @inject
    async def stage1_input(
        msg: Message,
        state: FSMContext,
        process_manager: FromDishka[NormalizerProcessManager],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        advisor: FromDishka[AdvisorContextSource],
    ) -> None:
        await start_cli_normalization(
            msg,
            state,
            bot,
            process_manager,
            event_context="cancel flight",
            advisor=advisor,
        )

    @parent.callback_query(
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
        StateFilter(NotFlownSG.waiting_llm_review),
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
            nf_full_ru=ctx.full_ru,
            nf_full_uz=ctx.full_uz,
        )
        await state.set_state(NotFlownSG.waiting_not_flown_date)
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="flight",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
            title_text=ActionPrompts.not_flown_date(),
        )
        if calendar_msg:
            await state.update_data(calendar_msg_id=calendar_msg.message_id)

    @parent.callback_query(
        StateFilter(
            NotFlownSG.waiting_input,
            NotFlownSG.waiting_llm_review,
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
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_final_new_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(NotFlownSG.waiting_not_flown_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        not_flown_marker: FromDishka[NotFlownMarker],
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
        data = await state.get_data()
        contact_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        calendar_msg_id = int(data.get("calendar_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        telegram_id = cb.from_user.id
        full_ru = str(data.get("nf_full_ru", ""))
        full_uz = str(data.get("nf_full_uz", ""))
        await state.clear()
        narrowed_lang: Literal["ru", "uz"] = "uz" if lang == "uz" else "ru"
        await not_flown_marker.mark_not_flown(
            contact_id=contact_id,
            telegram_id=telegram_id,
            original_lang=narrowed_lang,
            normalized_by_llm=True,
            not_flown_date=chosen.date(),
            full_ru=full_ru,
            full_uz=full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        # Bug #1: re-post the card fresh (deletes old card + calendar + CLI).
        await repost_main_card_fresh(
            bot,
            pot_session,
            telegram_id=telegram_id,
            card=card2,
            old_msg_id=entry_msg_id,
            clutter_msg_ids=[i for i in [calendar_msg_id, *cli_msg_ids] if i],
            webapp_url=settings.call.webapp_url,
        )
        logger.info(
            "not_flown_saved",
            telegram_id=telegram_id,
            contact_id=contact_id,
            not_flown_date=chosen.date().isoformat(),
        )

    @parent.callback_query(
        StateFilter(NotFlownSG.waiting_not_flown_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel(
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
        calendar_msg_id = int(data.get("calendar_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        delete_ids = [i for i in [calendar_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, delete_ids)
        fire_and_forget_sub_final_new_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["NotFlownSG", "create_not_flown_router"]
