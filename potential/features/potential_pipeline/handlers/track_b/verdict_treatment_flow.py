"""[🤒 Лечение] compound 2-stage flow: text description → end_date picker.

Phase S12 — one-step semantics for stage 1: trainee text → LLM → store
description fields in FSM → transition to waiting_end_date → calendar.
Stage 2 calendar pick writes the 2-event txn (ANALYSIS_RESULT +
ACTION_SCHEDULED treatment).

Partial-flow safety: stage 1 writes ZERO DB events. If the trainee closes
Telegram between stages or hits CANCEL, no orphan event remains.
"""

from __future__ import annotations

from typing import Any, Literal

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
from libs.templates.flows import FlowPrompts, flow_prompt_treatment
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
from potential.features.potential_pipeline.render.sub_doctor_1st import (
    fire_and_forget_sub_doctor_1st_render,
)
from potential.features.potential_pipeline.templates.doctor_1st_templates import (
    SubDoctor1stTemplates,
)
from potential.models.enums import TrackBStageKind
from potential.services.protocols import (
    AnalysisVerdictRecorder,
    CardFetcher,
    LLMNormalizer,
)

logger = structlog.get_logger(__name__)


async def _treatment_dynamic_prompt(
    telegram_id: int,
    entity_id: int,
    container: Any,
) -> str:
    try:
        fetcher: CardFetcher = await container.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
    except Exception:
        logger.warning(
            "treatment_dynamic_prompt_fetch_failed",
            telegram_id=telegram_id,
            contact_id=entity_id,
        )
        return await flow_prompt_treatment(
            telegram_id,
            entity_id,
            _lang_var.get(),
        )
    if card.treatment.kind == TrackBStageKind.ACTIVE:
        return SubDoctor1stTemplates.prompt_treatment_supplement()
    return await flow_prompt_treatment(telegram_id, entity_id, _lang_var.get())


class VerdictTreatmentSG(StatesGroup):
    waiting_input = State()
    waiting_end_date = State()


def create_verdict_treatment_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=VerdictTreatmentSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.VERDICT_TREATMENT),
        prompt_text=flow_prompt_treatment,
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="doctor_1st"),
        dynamic_prompt=_treatment_dynamic_prompt,
    )
    parent = Router(name="verdict_treatment_flow")
    parent.include_router(create_text_input_llm_router(config))

    # ===== Stage 1: input → store description, transition to waiting_end_date =====

    @parent.message(VerdictTreatmentSG.waiting_input, F.text)
    @inject
    async def stage1_input(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        assert msg.from_user is not None
        merge_card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=msg.from_user.id,
        )
        if (
            merge_card.treatment.kind == TrackBStageKind.ACTIVE
            and merge_card.treatment.full_ru
        ):
            raw = msg.text or ""
            merged = f"---EXISTING---\n{merge_card.treatment.full_ru}\n---NEW---\n{raw}"
            msg = msg.model_copy(update={"text": merged})
            logger.info(
                "verdict_treatment_merge_mode",
                telegram_id=msg.from_user.id,
                contact_id=entity_id,
            )
        ctx = await normalize_text_input(msg, state, llm)
        if ctx.llm_failed:
            await state.clear()
            card = await card_fetcher.fetch_card(
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
            )
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_doctor_1st_render(
                bot,
                ctx.telegram_id,
                card=card,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.update_data(
            short_ru=ctx.short_ru,
            short_uz=ctx.short_uz,
            full_ru=ctx.full_ru,
            full_uz=ctx.full_uz,
            description_lang=ctx.original_lang,
            description_normalized=ctx.normalized_by_llm,
        )
        await state.set_state(VerdictTreatmentSG.waiting_end_date)
        await show_stage2_calendar(
            bot=bot,
            ctx=ctx,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="doctor_1st",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            date_prompt=FlowPrompts.date_picker_treatment(),
        )

    # ===== Stage 1: CANCEL on text-input → restore sub-result =====

    @parent.callback_query(
        StateFilter(VerdictTreatmentSG.waiting_input),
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
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_doctor_1st_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    # ===== Stage 2: calendar select → 2-event txn → render main card =====

    @parent.callback_query(
        StateFilter(VerdictTreatmentSG.waiting_end_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        recorder: FromDishka[AnalysisVerdictRecorder],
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
        short_ru = str(data.get("short_ru", ""))
        short_uz = str(data.get("short_uz", ""))
        full_ru = str(data.get("full_ru", short_ru))
        full_uz = str(data.get("full_uz", short_uz))
        description_lang_raw = str(data.get("description_lang", "ru"))
        description_lang: Literal["ru", "uz"] = (
            "uz" if description_lang_raw == "uz" else "ru"
        )
        description_normalized = bool(data.get("description_normalized", False))

        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev = card.doctor_1st.scheduled_event_id
        if prev is None:
            logger.warning(
                "verdict_treatment_no_scheduled_event",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await recorder.record_verdict_treatment(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_analysis_event_id=prev,
            short_ru=short_ru,
            short_uz=short_uz,
            original_lang=description_lang,
            normalized_by_llm=description_normalized,
            treatment_end_date=chosen.date(),
            full_ru=full_ru,
            full_uz=full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card2,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url or "",
        )

    # ===== Stage 2: CANCEL on waiting_end_date → restore sub-result =====

    @parent.callback_query(
        StateFilter(VerdictTreatmentSG.waiting_end_date),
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
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_doctor_1st_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["VerdictTreatmentSG", "create_verdict_treatment_flow_router"]
