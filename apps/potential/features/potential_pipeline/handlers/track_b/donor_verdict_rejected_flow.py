"""[❌ Не подходит] 2-stage flow: CLI normalization → calendar → donor rejected.

Stage 1 writes ZERO DB events (partial-flow safety). Stage 2 calls
record_donor_verdict with the chosen donor_expected_at date.
Doctor_2nd rejection does NOT trigger GLOBAL STOP (S36 line 3041).
"""

from __future__ import annotations

import contextlib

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
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import (
    AdvisorContextSource,
    CardFetcher,
    DonorVerdictRecorder,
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


class DonorVerdictRejectedSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_date = State()


def create_donor_verdict_rejected_flow_router() -> Router:  # noqa: C901, PLR0915
    config = TextInputLLMConfig(
        states=DonorVerdictRejectedSG,
        entry_filter=TrackBSub.filter(
            F.action == TrackBSubAction.DONOR_REJECTED,
        ),
        prompt_text=static_prompt(ActionPrompts.donor_verdict_rejected_text),
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="doctor_2nd"),
    )
    parent = Router(name="donor_verdict_rejected_flow")
    parent.include_router(create_text_input_llm_router(config))

    # ===== Stage 1: CLI normalization → stash in FSM → show calendar =====

    @parent.message(
        StateFilter(
            DonorVerdictRejectedSG.waiting_input,
            DonorVerdictRejectedSG.waiting_llm_review,
        ),
        F.text,
    )
    @inject
    async def on_input_stage1(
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
            event_context="second doctor rejected",
            advisor=advisor,
        )

    @parent.callback_query(
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
        StateFilter(DonorVerdictRejectedSG.waiting_llm_review),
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
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.doctor_2nd.scheduled_event_id
        if prev is None:
            logger.warning(
                "donor_verdict_rejected_no_scheduled_stage1",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            await state.clear()
            return
        await state.update_data(
            full_ru=ctx.full_ru,
            full_uz=ctx.full_uz,
            previous_event_id=prev,
        )
        await state.set_state(DonorVerdictRejectedSG.waiting_date)
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="doctor_2nd",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
            title_text=ActionPrompts.donor_verdict_rejected_date(),
        )
        if calendar_msg:
            await state.update_data(calendar_msg_id=calendar_msg.message_id)

    @parent.callback_query(
        StateFilter(
            DonorVerdictRejectedSG.waiting_input,
            DonorVerdictRejectedSG.waiting_llm_review,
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
        if not contact_id or not entry_msg_id:
            return
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_donor_verdict_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    # ===== Stage 2: calendar → save donor_expected_at → render main card =====

    @parent.callback_query(
        StateFilter(DonorVerdictRejectedSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        recorder: FromDishka[DonorVerdictRecorder],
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
        previous_event_id = int(data.get("previous_event_id", 0))
        if not entity_id or not previous_event_id:
            logger.warning(
                "donor_verdict_rejected_stage2_missing_fsm_data",
                telegram_id=telegram_id,
                contact_id=entity_id,
                previous_event_id=previous_event_id,
            )
            await state.clear()
            return
        full_ru = str(data.get("full_ru", ""))
        full_uz = str(data.get("full_uz", ""))
        original_lang = str(data.get("original_lang", "ru"))
        normalized_by_llm = bool(data.get("normalized_by_llm", False))
        await state.clear()
        await recorder.record_donor_verdict(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=previous_event_id,
            verdict="rejected",
            donor_expected_at=chosen.date(),
            original_lang=original_lang,
            normalized_by_llm=normalized_by_llm,
            full_ru=full_ru,
            full_uz=full_uz,
        )
        logger.info(
            "donor_verdict_rejected_saved_via_calendar",
            telegram_id=telegram_id,
            contact_id=entity_id,
            donor_expected_at=chosen.date().isoformat(),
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

    # ===== Stage 2 CANCEL: calendar → restore sub-donor-verdict =====

    @parent.callback_query(
        StateFilter(DonorVerdictRejectedSG.waiting_date),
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
        contact_id = data.get("contact_id")
        entry_msg_id = data.get("entry_msg_id")
        calendar_msg_id = int(data.get("calendar_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        if contact_id is None or entry_msg_id is None:
            logger.warning(
                "donor_verdict_rejected_stage2_cancel_missing_fsm",
                telegram_id=telegram_id,
            )
            await state.clear()
            return
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=int(contact_id),
            telegram_id=telegram_id,
        )
        delete_ids = [i for i in [calendar_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, delete_ids)
        fire_and_forget_sub_donor_verdict_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["DonorVerdictRejectedSG", "create_donor_verdict_rejected_flow_router"]
