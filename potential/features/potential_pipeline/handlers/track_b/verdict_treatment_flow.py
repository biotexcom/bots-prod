"""[🤒 Лечение] compound 2-stage flow: text description → end_date picker.

Phase S12 — one-step semantics for stage 1: trainee text → LLM → store
description fields in FSM → transition to waiting_end_date → calendar.
Stage 2 calendar pick writes the 2-event txn (ANALYSIS_RESULT +
ACTION_SCHEDULED treatment).

Partial-flow safety: stage 1 writes ZERO DB events. If the trainee closes
Telegram between stages or hits CANCEL, no orphan event remains.
"""

from __future__ import annotations

from typing import Literal

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram_calendar import SimpleCalendarCallback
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
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_analyses_result import (
    fire_and_forget_sub_analyses_result_render,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    VerdictTreatmentTemplates,
)
from potential.services.protocols import (
    AnalysisVerdictRecorder,
    CardFetcher,
    LLMNormalizer,
)

logger = structlog.get_logger(__name__)


class VerdictTreatmentSG(StatesGroup):
    waiting_input = State()
    waiting_end_date = State()


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return VerdictTreatmentTemplates.prompt_description()


def create_verdict_treatment_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=VerdictTreatmentSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.VERDICT_TREATMENT),
        prompt_text=_prompt,
        btn_cancel_label=VerdictTreatmentTemplates.btn_cancel(),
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
        ctx = await normalize_text_input(msg, state, llm)
        # S13 sub-scope D: LLM failure → render source surface (sub-analyses-result)
        # with category-scoped banner; stage 2 calendar transition aborted.
        if ctx.llm_failed:
            await state.clear()
            card = await card_fetcher.fetch_card(
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
            )
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_analyses_result_render(
                bot,
                ctx.telegram_id,
                contact=card.contact,
                state=card.track_b,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.update_data(
            description_ru=ctx.short_ru,
            description_uz=ctx.short_uz,
            description_full_ru=ctx.full_ru,
            description_full_uz=ctx.full_uz,
            description_lang=ctx.original_lang,
            description_normalized=ctx.normalized_by_llm,
        )
        await state.set_state(VerdictTreatmentSG.waiting_end_date)
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        kb = await calendar.start_calendar()
        kb.inline_keyboard.append(
            [
                InlineKeyboardButton(
                    text=VerdictTreatmentTemplates.btn_cancel_picker(),
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        )
        description_preview = ctx.short_uz if lang == "uz" else ctx.short_ru
        await edit_message(
            bot,
            chat_id=ctx.telegram_id,
            message_id=ctx.entry_msg_id,
            text=VerdictTreatmentTemplates.picker_title_end_date(description_preview),
            reply_markup=kb,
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
        fire_and_forget_sub_analyses_result_render(
            bot,
            telegram_id,
            contact=card.contact,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    # ===== Stage 2: calendar select → 2-event txn → render main card =====

    @parent.callback_query(
        StateFilter(VerdictTreatmentSG.waiting_end_date),
        SimpleCalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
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
        assert cb.from_user is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        description_ru = str(data.get("description_ru", ""))
        description_uz = str(data.get("description_uz", ""))
        description_full_ru = str(data.get("description_full_ru", description_ru))
        description_full_uz = str(data.get("description_full_uz", description_uz))
        description_lang_raw = str(data.get("description_lang", "ru"))
        description_lang: Literal["ru", "uz"] = (
            "uz" if description_lang_raw == "uz" else "ru"
        )
        description_normalized = bool(data.get("description_normalized", False))

        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev = card.track_b.submitted_event_id
        if prev is None:
            logger.warning(
                "verdict_record_no_active_submission",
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
            doctor_note_ru=description_ru,
            doctor_note_uz=description_uz,
            original_lang=description_lang,
            normalized_by_llm=description_normalized,
            treatment_end_date=chosen.date(),
            full_ru=description_full_ru,
            full_uz=description_full_uz,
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
        fire_and_forget_sub_analyses_result_render(
            bot,
            telegram_id,
            contact=card.contact,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["VerdictTreatmentSG", "create_verdict_treatment_flow_router"]
