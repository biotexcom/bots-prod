"""[🤒 Лечение] compound 2-stage flow: text description -> end_date picker.

Stage 1: TextInputWithLLMFlow collects doctor_note (description).
  on_save stores description_ru/uz/lang/normalized in FSM data + transitions
  to waiting_end_date + edits message to a calendar.
  on_cancel restores sub-analyses-result.

Stage 2: SimpleCalendar pick on waiting_end_date state.
  Reads description from FSM data + calls record_verdict_treatment
  (atomic 2-event txn: ANALYSIS_RESULT + ACTION_SCHEDULED treatment, in that
  order so the cycle transitions to TREATMENT_ACTIVE).
  Re-renders main card.
  on_cancel restores sub-analyses-result.

Partial-flow safety: stage 1 SAVE writes ZERO DB events. If the trainee
closes Telegram between stages or hits CANCEL on the calendar, the FSM
state is dropped and no orphan events remain in candidate_events.
"""

from __future__ import annotations

from typing import Literal

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton
from aiogram_calendar import SimpleCalendarCallback
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    build_save_context,
    create_text_input_llm_router,
)
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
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
from potential.services.protocols import AnalysisVerdictRecorder, CardFetcher

logger = structlog.get_logger(__name__)


class VerdictTreatmentSG(StatesGroup):
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()
    waiting_end_date = State()


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return VerdictTreatmentTemplates.prompt_description()


async def _confirm(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return VerdictTreatmentTemplates.confirm_description(
        original=original,
        normalized=normalized,
    )


async def _manual(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return VerdictTreatmentTemplates.manual_description()


async def _llm_failed(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang, normalized
    return VerdictTreatmentTemplates.llm_failed_description(original=original)


def create_verdict_treatment_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=VerdictTreatmentSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.VERDICT_TREATMENT),
        prompt_text=_prompt,
        confirm_text=_confirm,
        manual_prompt_text=_manual,
        llm_failed_text=_llm_failed,
        btn_save_label=VerdictTreatmentTemplates.btn_save(),
        btn_edit_label=VerdictTreatmentTemplates.btn_edit(),
        btn_cancel_label=VerdictTreatmentTemplates.btn_cancel(),
    )
    parent = Router(name="verdict_treatment_flow")
    parent.include_router(create_text_input_llm_router(config))

    # ===== Stage 1: SAVE -- store description, transition to waiting_end_date =====

    @parent.callback_query(
        StateFilter(
            VerdictTreatmentSG.waiting_confirm,
            VerdictTreatmentSG.waiting_manual_confirm,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    @inject
    async def stage1_save(
        cb: CallbackQuery,
        state: FSMContext,
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await build_save_context(cb, state)
        await state.update_data(
            description_ru=ctx.reason_ru,
            description_uz=ctx.reason_uz,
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
        description_preview = ctx.reason_uz if lang == "uz" else ctx.reason_ru
        await edit_message(
            bot,
            chat_id=ctx.telegram_id,
            message_id=ctx.entry_msg_id,
            text=VerdictTreatmentTemplates.picker_title_end_date(description_preview),
            reply_markup=kb,
        )
        logger.info(
            "verdict_treatment_description_saved",
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )

    # ===== Stage 1: CANCEL on text-input states -> restore sub-result =====

    @parent.callback_query(
        StateFilter(
            VerdictTreatmentSG.waiting_input,
            VerdictTreatmentSG.waiting_confirm,
            VerdictTreatmentSG.waiting_manual,
            VerdictTreatmentSG.waiting_manual_confirm,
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

    # ===== Stage 2: calendar select -> 2-event txn -> render main card =====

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

    # ===== Stage 2: CANCEL on waiting_end_date -> restore sub-result =====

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
