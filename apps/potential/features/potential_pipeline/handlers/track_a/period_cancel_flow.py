"""[❌ Отказ] compound 2-stage flow: reason text → cancel date calendar.

Phase S50 — interactive CLI normalization: manager writes → Claude normalizes
+ streams → manager confirms/corrects → calendar → save.
"""

from __future__ import annotations

from typing import Literal

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from apps.potential.features.potential_pipeline.handlers.confirm_flow import (
    CalendarHandoff,
    cancel_stage1_to_subcard,
    cancel_stage2_to_subcard,
    confirm_stage1_to_calendar,
    render_sub_period,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
)
from apps.potential.features.potential_pipeline.render.repost import (
    repost_main_card_fresh,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.flows.text_input_cli import start_cli_normalization
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import (
    AdvisorContextSource,
    CardFetcher,
    PeriodCanceller,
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


class PeriodCancelSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_cancel_date = State()


def create_period_cancel_router() -> Router:
    config = TextInputLLMConfig(
        states=PeriodCancelSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.WAITING_CANCEL),
        prompt_text=static_prompt(ActionPrompts.period_cancel_text),
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="period"),
    )
    parent = Router(name="period_cancel_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(
        StateFilter(PeriodCancelSG.waiting_input, PeriodCancelSG.waiting_llm_review),
        F.text,
    )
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
            event_context="cancel period waiting",
            advisor=advisor,
        )

    @parent.callback_query(
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
        StateFilter(PeriodCancelSG.waiting_llm_review),
    )
    @inject
    async def stage1_confirm(
        cb: CallbackQuery,
        state: FSMContext,
        process_manager: FromDishka[NormalizerProcessManager],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        await confirm_stage1_to_calendar(
            cb,
            state,
            bot,
            card_fetcher,
            process_manager,
            CalendarHandoff(
                next_state=PeriodCancelSG.waiting_cancel_date,
                track_context="period",
                title_text=ActionPrompts.period_cancel_date(),
                stash_ru_key="cancel_full_ru",
                stash_uz_key="cancel_full_uz",
            ),
        )

    @parent.callback_query(
        StateFilter(
            PeriodCancelSG.waiting_input,
            PeriodCancelSG.waiting_llm_review,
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
        await cancel_stage1_to_subcard(
            cb,
            state,
            card_fetcher,
            bot,
            render=render_sub_period,
        )

    @parent.callback_query(
        StateFilter(PeriodCancelSG.waiting_cancel_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        canceller: FromDishka[PeriodCanceller],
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
        full_ru = str(data.get("cancel_full_ru", ""))
        full_uz = str(data.get("cancel_full_uz", ""))
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        prev = card.period.waiting_event_id
        if prev is None:
            logger.warning(
                "period_cancel_no_active_waiting",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            await state.clear()
            return
        await state.clear()
        narrowed_lang: Literal["ru", "uz"] = "uz" if lang == "uz" else "ru"
        await canceller.cancel_waiting_period(
            contact_id=contact_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            original_lang=narrowed_lang,
            normalized_by_llm=True,
            cancel_date=chosen.date(),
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
            "period_cancelled_saved",
            telegram_id=telegram_id,
            contact_id=contact_id,
            cancel_date=chosen.date().isoformat(),
        )

    @parent.callback_query(
        StateFilter(PeriodCancelSG.waiting_cancel_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        await cancel_stage2_to_subcard(
            cb,
            state,
            card_fetcher,
            bot,
            render=render_sub_period,
        )

    return parent


__all__ = ["PeriodCancelSG", "create_period_cancel_router"]
