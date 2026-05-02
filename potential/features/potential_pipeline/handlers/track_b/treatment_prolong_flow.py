"""[📅 Продлить] compound 2-stage flow: addition text → new end_date.

Phase S12 — one-step semantics for stage 1.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram_calendar import SimpleCalendarCallback
from dishka import FromDishka
from dishka.integrations.aiogram import inject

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
from libs.config import Settings
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    fire_and_forget_sub_treatment_render,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    TreatmentProlongTemplates,
)
from potential.services.protocols import (
    CardFetcher,
    LLMNormalizer,
    TreatmentProlonger,
)

logger = structlog.get_logger(__name__)


class TreatmentProlongSG(StatesGroup):
    waiting_input = State()
    waiting_end_date = State()


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return TreatmentProlongTemplates.prompt_addition("")


def create_treatment_prolong_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=TreatmentProlongSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.TREATMENT_PROLONG),
        prompt_text=_prompt,
        btn_cancel_label=TreatmentProlongTemplates.btn_cancel(),
    )
    parent = Router(name="treatment_prolong_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(TreatmentProlongSG.waiting_input, F.text)
    @inject
    async def stage1_input(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        # S13 sub-scope D: LLM failure → render sub-treatment with banner; abort
        # the stage 2 calendar transition.
        if ctx.llm_failed:
            await state.clear()
            card = await card_fetcher.fetch_card(
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
            )
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_treatment_render(
                bot,
                ctx.telegram_id,
                contact=card.contact,
                state=card.track_b,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.update_data(
            addition_ru=ctx.short_ru,
            addition_uz=ctx.short_uz,
            addition_full_ru=ctx.full_ru,
            addition_full_uz=ctx.full_uz,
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
        preview = ctx.short_uz if lang == "uz" else ctx.short_ru
        await edit_message(
            bot,
            chat_id=ctx.telegram_id,
            message_id=ctx.entry_msg_id,
            text=TreatmentProlongTemplates.picker_title_new_end(preview),
            reply_markup=kb,
        )

    @parent.callback_query(
        StateFilter(TreatmentProlongSG.waiting_input),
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
        addition_ru = str(data.get("addition_ru", ""))
        addition_uz = str(data.get("addition_uz", ""))
        addition_full_ru = str(data.get("addition_full_ru", addition_ru))
        addition_full_uz = str(data.get("addition_full_uz", addition_uz))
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
            original_lang=addition_lang,  # type: ignore[arg-type]
            normalized_by_llm=addition_normalized,
            new_end_date=chosen.date(),
            full_ru=addition_full_ru,
            full_uz=addition_full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        # S13 sub-scope B: SAVE → main card, not source sub-treatment.
        # See PM-S13-4: tiny race window with concurrent CALL_END webhook is
        # acceptable since trainee in `potential` tab is not in `obzvon` tab.
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card2,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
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
