"""[📅 Продлить] compound 2-stage flow: addition text -> new end_date."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton
from aiogram_calendar import SimpleCalendarCallback
from dishka import FromDishka
from dishka.integrations.aiogram import inject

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
from potential.features.potential_pipeline.render.sub_treatment import (
    fire_and_forget_sub_treatment_render,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    TreatmentProlongTemplates,
)
from potential.services.protocols import CardFetcher, TreatmentProlonger

logger = structlog.get_logger(__name__)


class TreatmentProlongSG(StatesGroup):
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()
    waiting_end_date = State()


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, lang
    # entity_id is contact_id; we don't have access to current description
    # here -- pass empty placeholder, the consumer's CONFIRM step shows it.
    return TreatmentProlongTemplates.prompt_addition("")


async def _confirm(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return TreatmentProlongTemplates.confirm_addition(
        original=original,
        normalized=normalized,
    )


async def _manual(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return TreatmentProlongTemplates.manual_prompt()


async def _llm_failed(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang, normalized
    return TreatmentProlongTemplates.llm_failed(original=original)


def create_treatment_prolong_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=TreatmentProlongSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.TREATMENT_PROLONG),
        prompt_text=_prompt,
        confirm_text=_confirm,
        manual_prompt_text=_manual,
        llm_failed_text=_llm_failed,
        btn_save_label=TreatmentProlongTemplates.btn_save(),
        btn_edit_label=TreatmentProlongTemplates.btn_edit(),
        btn_cancel_label=TreatmentProlongTemplates.btn_cancel(),
    )
    parent = Router(name="treatment_prolong_flow")
    parent.include_router(create_text_input_llm_router(config))

    # Stage 1 SAVE -- store description, transition to waiting_end_date.

    @parent.callback_query(
        StateFilter(
            TreatmentProlongSG.waiting_confirm,
            TreatmentProlongSG.waiting_manual_confirm,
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
            addition_ru=ctx.reason_ru,
            addition_uz=ctx.reason_uz,
            addition_lang=ctx.original_lang,
            addition_normalized=ctx.normalized_by_llm,
        )
        await state.set_state(TreatmentProlongSG.waiting_end_date)
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        kb = await calendar.start_calendar()
        kb.inline_keyboard.append(
            [
                InlineKeyboardButton(
                    text=TreatmentProlongTemplates.btn_cancel_picker(),
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        )
        preview = ctx.reason_uz if lang == "uz" else ctx.reason_ru
        await edit_message(
            bot,
            chat_id=ctx.telegram_id,
            message_id=ctx.entry_msg_id,
            text=TreatmentProlongTemplates.picker_title_new_end(preview),
            reply_markup=kb,
        )
        logger.info(
            "treatment_prolong_description_saved",
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )

    @parent.callback_query(
        StateFilter(
            TreatmentProlongSG.waiting_input,
            TreatmentProlongSG.waiting_confirm,
            TreatmentProlongSG.waiting_manual,
            TreatmentProlongSG.waiting_manual_confirm,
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
        fire_and_forget_sub_treatment_render(
            bot,
            telegram_id,
            contact=card.contact,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(TreatmentProlongSG.waiting_end_date),
        SimpleCalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
        state: FSMContext,
        prolonger: FromDishka[TreatmentProlonger],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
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
        addition_ru = str(data.get("addition_ru", ""))
        addition_uz = str(data.get("addition_uz", ""))
        addition_lang = str(data.get("addition_lang", "ru"))
        addition_normalized = bool(data.get("addition_normalized", False))

        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev = card.track_b.treatment_event_id
        if prev is None:
            logger.warning(
                "treatment_prolong_no_active_treatment",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await prolonger.prolong_treatment(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            added_description_ru=addition_ru,
            added_description_uz=addition_uz,
            original_lang=addition_lang,
            normalized_by_llm=addition_normalized,
            new_end_date=chosen.date(),
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_treatment_render(
            bot,
            telegram_id,
            contact=card2.contact,
            state=card2.track_b,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(TreatmentProlongSG.waiting_end_date),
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
        fire_and_forget_sub_treatment_render(
            bot,
            telegram_id,
            contact=card.contact,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["TreatmentProlongSG", "create_treatment_prolong_flow_router"]
