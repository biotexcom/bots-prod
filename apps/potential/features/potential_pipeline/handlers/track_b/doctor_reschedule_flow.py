"""[📅 Перенести] doctor 1st / 2nd compound 2-stage flow — ONE factory, 2 configs.

The compound 2-stage text+date flow (handlers-potential.md §37): stage 1 = reason text
→ LLM normalize → confirm/✏️ (writes ZERO DB events); stage 2 = calendar →
AnalysisService.reschedule_doctor (ACTION_EXTENDED on the schedule chain) →
repost main card. CANCEL at any step re-renders the SOURCE sub-card via
state.set_state(None) (§33/§34). Stays in potential (uses
RedisPotentialSession / repost_main_card_fresh) — NOT libs. Migrating the 5
older reschedule flows onto this factory is a follow-up candidate, not this
phase.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
    show_stage2_calendar,
)
from apps.potential.features.potential_pipeline.render.repost import (
    repost_main_card_fresh,
)
from apps.potential.features.potential_pipeline.render.sub_doctor_1st import (
    fire_and_forget_sub_doctor_1st_render,
)
from apps.potential.features.potential_pipeline.render.sub_donor_verdict import (
    fire_and_forget_sub_donor_verdict_render,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.flows.text_input_cli import (
    handle_confirm_callback,
    start_cli_normalization,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import (
    AdvisorContextSource,
    CardFetcher,
    DoctorRescheduler,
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


class Doctor1stRescheduleSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_new_date = State()


class Doctor2ndRescheduleSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_new_date = State()


@dataclass(frozen=True, slots=True)
class DoctorRescheduleConfig:
    # `stage` doubles as the flow-screen TrackContext (its Literal is a subtype)
    # — one field, so a stage↔screen mismatch is unrepresentable.
    stage: Literal["doctor_1st", "doctor_2nd"]
    states: type[StatesGroup]
    entry_action: TrackBSubAction
    reason_prompt: Callable[[], str]
    date_title: Callable[[], str]
    event_context: str
    read_scheduled_event_id: Callable[[PotentialCardData], int | None]
    fire_source_subcard_render: Callable[..., None]
    router_name: str
    no_active_event: str


DOCTOR_1ST_RESCHEDULE_CONFIG = DoctorRescheduleConfig(
    stage="doctor_1st",
    states=Doctor1stRescheduleSG,
    entry_action=TrackBSubAction.DOCTOR1_RESCHEDULE,
    reason_prompt=ActionPrompts.doctor_1st_reschedule_text,
    date_title=ActionPrompts.doctor_1st_reschedule_date,
    event_context="reschedule doctor visit",
    read_scheduled_event_id=lambda card: card.doctor_1st.scheduled_event_id,
    fire_source_subcard_render=fire_and_forget_sub_doctor_1st_render,
    router_name="doctor_1st_reschedule_flow",
    no_active_event="doctor_1st_reschedule_no_active_appointment",
)

DOCTOR_2ND_RESCHEDULE_CONFIG = DoctorRescheduleConfig(
    stage="doctor_2nd",
    states=Doctor2ndRescheduleSG,
    entry_action=TrackBSubAction.DONOR_RESCHEDULE,
    reason_prompt=ActionPrompts.doctor_2nd_reschedule_text,
    date_title=ActionPrompts.doctor_2nd_reschedule_date,
    event_context="reschedule second doctor visit",
    read_scheduled_event_id=lambda card: card.doctor_2nd.scheduled_event_id,
    fire_source_subcard_render=fire_and_forget_sub_donor_verdict_render,
    router_name="doctor_2nd_reschedule_flow",
    no_active_event="doctor_2nd_reschedule_no_active_appointment",
)


def create_doctor_reschedule_router(cfg: DoctorRescheduleConfig) -> Router:  # noqa: C901, PLR0915
    text_cfg = TextInputLLMConfig(
        states=cfg.states,
        entry_filter=TrackBSub.filter(F.action == cfg.entry_action),
        prompt_text=static_prompt(cfg.reason_prompt),
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context=cfg.stage),
    )
    waiting_input = text_cfg.state("waiting_input")
    waiting_llm_review = text_cfg.state("waiting_llm_review")
    waiting_new_date = text_cfg.state("waiting_new_date")

    parent = Router(name=cfg.router_name)
    parent.include_router(create_text_input_llm_router(text_cfg))

    @parent.message(waiting_input, F.text)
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
            event_context=cfg.event_context,
            advisor=advisor,
        )

    @parent.callback_query(
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
        StateFilter(waiting_llm_review),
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
            reason_full_ru=ctx.full_ru,
            reason_full_uz=ctx.full_uz,
        )
        await state.set_state(waiting_new_date)
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context=cfg.stage,
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
            title_text=cfg.date_title(),
        )
        if calendar_msg:
            await state.update_data(calendar_msg_id=calendar_msg.message_id)

    @parent.callback_query(
        StateFilter(waiting_input, waiting_llm_review),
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
        # Same analytics key as every other flow — never forked per stage;
        # contact_id + the bound contextvars attribute it.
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
        cfg.fire_source_subcard_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(waiting_new_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        rescheduler: FromDishka[DoctorRescheduler],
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
        prev = cfg.read_scheduled_event_id(card)
        if prev is None:
            # Race guard: a verdict landed while the flow was open — the stage
            # is no longer ACTIVE; write nothing (mirror the prev-is-None race
            # guard, handlers-potential.md §37 stage 2). Repost the fresh main
            # card — it shows the stage's real closed state and removes the
            # calendar/CLI clutter, so the click never lands on a dead screen
            # (logging.md §5 no-silent-failure).
            logger.warning(
                cfg.no_active_event,
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            await state.clear()
            await repost_main_card_fresh(
                bot,
                pot_session,
                telegram_id=telegram_id,
                card=card,
                old_msg_id=entry_msg_id,
                clutter_msg_ids=[i for i in [calendar_msg_id, *cli_msg_ids] if i],
                webapp_url=settings.call.webapp_url,
            )
            return
        await state.clear()
        await rescheduler.reschedule_doctor(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            new_scheduled_date=chosen.date(),
            stage=cfg.stage,
            full_ru=full_ru,
            full_uz=full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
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
        StateFilter(waiting_new_date),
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
        cfg.fire_source_subcard_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = [
    "DOCTOR_1ST_RESCHEDULE_CONFIG",
    "DOCTOR_2ND_RESCHEDULE_CONFIG",
    "Doctor1stRescheduleSG",
    "Doctor2ndRescheduleSG",
    "DoctorRescheduleConfig",
    "create_doctor_reschedule_router",
]
