"""[📅 Перенести] other end_date compound 2-stage flow.

Phase S14 Rule 11, Task 10.5.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.callbacks import (
    TrackCSub,
    TrackCSubAction,
)
from apps.potential.features.potential_pipeline.handlers.confirm_flow import (
    CalendarHandoff,
    cancel_stage1_to_subcard,
    cancel_stage2_to_subcard,
    confirm_stage1_to_calendar,
    render_sub_other,
    stashed_importance,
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
    OtherRescheduler,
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


class OtherRescheduleSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_new_date = State()


def create_other_reschedule_router() -> Router:
    config = TextInputLLMConfig(
        states=OtherRescheduleSG,
        entry_filter=TrackCSub.filter(F.action == TrackCSubAction.OTHER_RESCHEDULE),
        prompt_text=static_prompt(ActionPrompts.other_reschedule_text),
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="other"),
    )
    parent = Router(name="other_reschedule_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(
        StateFilter(
            OtherRescheduleSG.waiting_input, OtherRescheduleSG.waiting_llm_review
        ),
        F.text,
    )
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
            event_context="reschedule Other blocker",
            advisor=advisor,
        )

    @parent.callback_query(
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
        StateFilter(OtherRescheduleSG.waiting_llm_review),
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
                next_state=OtherRescheduleSG.waiting_new_date,
                track_context="other",
                title_text=ActionPrompts.other_reschedule_date(),
                stash_ru_key="reason_full_ru",
                stash_uz_key="reason_full_uz",
            ),
        )

    @parent.callback_query(
        StateFilter(
            OtherRescheduleSG.waiting_input,
            OtherRescheduleSG.waiting_llm_review,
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
            render=render_sub_other,
        )

    @parent.callback_query(
        StateFilter(OtherRescheduleSG.waiting_new_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        rescheduler: FromDishka[OtherRescheduler],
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
        full_ru = str(data.get("reason_full_ru", ""))
        full_uz = str(data.get("reason_full_uz", ""))

        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev = card.track_c.other_event_id
        if prev is None:
            logger.warning(
                "other_reschedule_no_active_other",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await rescheduler.reschedule_other(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            new_end_date=chosen.date(),
            full_ru=full_ru,
            full_uz=full_uz,
            important=stashed_importance(data),
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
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

    @parent.callback_query(
        StateFilter(OtherRescheduleSG.waiting_new_date),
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
            render=render_sub_other,
        )

    return parent


__all__ = ["OtherRescheduleSG", "create_other_reschedule_router"]
