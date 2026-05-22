"""[❌ Не подходит] compound 2-stage flow: LLM → calendar → donor rejected.

Stage 1 writes ZERO DB events (partial-flow safety). Stage 2 calls
record_donor_verdict with the chosen donor_expected_at date.
Doctor_2nd rejection does NOT trigger GLOBAL STOP (S36 line 3041).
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

from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
    normalize_text_input,
)
from libs.i18n import _lang_var
from libs.telegram.calendar import CalendarCallback
from libs.templates.flows import FlowPrompts, flow_prompt_doctor_rejected
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
    show_stage2_calendar,
)
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_donor_verdict import (
    fire_and_forget_sub_donor_verdict_render,
)
from potential.services.protocols import (
    CardFetcher,
    DonorVerdictRecorder,
    LLMNormalizer,
)

logger = structlog.get_logger(__name__)


class DonorVerdictRejectedSG(StatesGroup):
    waiting_input = State()
    waiting_date = State()


def create_donor_verdict_rejected_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=DonorVerdictRejectedSG,
        entry_filter=TrackBSub.filter(
            F.action == TrackBSubAction.DONOR_REJECTED,
        ),
        prompt_text=flow_prompt_doctor_rejected,
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="doctor_2nd"),
    )
    parent = Router(name="donor_verdict_rejected_flow")
    parent.include_router(create_text_input_llm_router(config))

    # ===== Stage 1: LLM text → stash in FSM → show calendar =====

    @parent.message(DonorVerdictRejectedSG.waiting_input, F.text)
    @inject
    async def on_input_stage1(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.track_b.analysis_result_event_id
        if prev is None:
            logger.warning(
                "donor_verdict_rejected_no_analysis_result",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            await state.clear()
            fire_and_forget_sub_donor_verdict_render(
                bot,
                ctx.telegram_id,
                card=card,
                state=card.track_b,
                msg_id=ctx.entry_msg_id,
            )
            return
        if ctx.llm_failed:
            await state.clear()
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_donor_verdict_render(
                bot,
                ctx.telegram_id,
                card=card,
                state=card.track_b,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.update_data(
            short_ru=ctx.short_ru,
            short_uz=ctx.short_uz,
            full_ru=ctx.full_ru,
            full_uz=ctx.full_uz,
            previous_event_id=prev,
            original_lang=ctx.original_lang,
            normalized_by_llm=ctx.normalized_by_llm,
        )
        await state.set_state(DonorVerdictRejectedSG.waiting_date)
        await show_stage2_calendar(
            bot=bot,
            ctx=ctx,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="doctor_2nd",
            date_prompt=FlowPrompts.date_picker_doctor_rejected(),
        )
        logger.info(
            "donor_verdict_rejected_stage1_to_calendar",
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
        )

    # ===== Stage 1 CANCEL: text-input → restore sub-donor-verdict =====

    @parent.callback_query(
        StateFilter(DonorVerdictRejectedSG.waiting_input),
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
        contact_id = data.get("contact_id")
        entry_msg_id = data.get("entry_msg_id")
        if contact_id is None or entry_msg_id is None:
            logger.warning(
                "donor_verdict_rejected_stage1_cancel_missing_fsm",
                telegram_id=telegram_id,
            )
            await state.clear()
            return
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=int(contact_id),
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_donor_verdict_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=int(entry_msg_id),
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
        short_ru = str(data.get("short_ru", ""))
        short_uz = str(data.get("short_uz", ""))
        full_ru = str(data.get("full_ru", short_ru))
        full_uz = str(data.get("full_uz", short_uz))
        original_lang = str(data.get("original_lang", "ru"))
        normalized_by_llm = bool(data.get("normalized_by_llm", False))
        await state.clear()
        await recorder.record_donor_verdict(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=previous_event_id,
            verdict="rejected",
            donor_expected_at=chosen.date(),
            short_ru=short_ru,
            short_uz=short_uz,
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
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url or "",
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
        fire_and_forget_sub_donor_verdict_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=int(entry_msg_id),
        )

    return parent


__all__ = ["DonorVerdictRejectedSG", "create_donor_verdict_rejected_flow_router"]
