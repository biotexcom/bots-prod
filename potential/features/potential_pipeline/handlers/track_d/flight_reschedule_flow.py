"""[📅 Перенести] in sub_final_new → 2-button choice → reschedule_flight (Phase S16c).

Same pattern as dif_reschedule_flow.py. Cancel → sub_final_new. Save → main card.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    normalize_text_input,
)
from libs.i18n import _lang_var, _t
from libs.telegram.calendar import CalendarCallback
from libs.telegram.edit_message import edit_message
from libs.templates.flows import flow_prompt_text_input
from potential.features.potential_pipeline.callbacks import (
    TrackDSub,
    TrackDSubAction,
)
from potential.features.potential_pipeline.handlers.track_d.states import (
    FlightRescheduleSG,
)
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_final_new import (
    fire_and_forget_sub_final_new_render,
)
from potential.features.potential_pipeline.templates.track_d import SubFinalNewTemplates
from potential.services.protocols import CardFetcher, FlightRescheduler, LLMNormalizer

logger = structlog.get_logger(__name__)

_FLY_DATE_ONLY_CB = "trkd_fly_resc_date"
_FLY_CLARIFY_CB = "trkd_fly_resc_llm"


def _choice_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=_t(ru="📅 Только дата", uz="📅 Faqat sana"),
                    callback_data=_FLY_DATE_ONLY_CB,
                ),
                InlineKeyboardButton(
                    text=_t(ru="📝 Уточнить", uz="📝 Aniqlashtirish"),
                    callback_data=_FLY_CLARIFY_CB,
                ),
            ],
            [
                InlineKeyboardButton(
                    text=SubFinalNewTemplates.btn_back(),
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        ],
    )


def _cancel_only_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=SubFinalNewTemplates.btn_back(),
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        ],
    )


def create_flight_reschedule_router() -> Router:
    parent = Router(name="flight_reschedule_flow")

    @parent.callback_query(TrackDSub.filter(F.action == TrackDSubAction.FLY_RESC))
    @inject
    async def on_entry(
        cb: CallbackQuery,
        callback_data: TrackDSub,
        state: FSMContext,
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        assert cb.message is not None
        contact_id = callback_data.contact_id
        telegram_id = cb.from_user.id
        entry_msg_id = cb.message.message_id
        await state.update_data(
            contact_id=contact_id,
            entry_msg_id=entry_msg_id,
        )
        await state.set_state(FlightRescheduleSG.waiting_choice)
        kb = _choice_keyboard()
        await edit_message(
            bot,
            chat_id=telegram_id,
            message_id=entry_msg_id,
            text=_t(ru="Выбери как перенести:", uz="Ko'chirish usulini tanlang:"),
            reply_markup=kb,
        )

    @parent.callback_query(
        StateFilter(FlightRescheduleSG.waiting_choice),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def choice_cancel(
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
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_final_new_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(FlightRescheduleSG.waiting_choice),
        F.data == _FLY_DATE_ONLY_CB,
    )
    @inject
    async def date_only_entry(
        cb: CallbackQuery,
        state: FSMContext,
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(FlightRescheduleSG.waiting_date)
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        kb = await calendar.start_calendar()
        kb.inline_keyboard.append(
            [
                InlineKeyboardButton(
                    text=SubFinalNewTemplates.btn_back(),
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        )
        await edit_message(
            bot,
            chat_id=telegram_id,
            message_id=entry_msg_id,
            text=SubFinalNewTemplates.body(),
            reply_markup=kb,
        )

    @parent.callback_query(
        StateFilter(FlightRescheduleSG.waiting_choice),
        F.data == _FLY_CLARIFY_CB,
    )
    @inject
    async def clarify_entry(
        cb: CallbackQuery,
        state: FSMContext,
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        lang = _lang_var.get()
        text = await flow_prompt_text_input(telegram_id, entity_id, lang)
        await state.set_state(FlightRescheduleSG.waiting_input)
        await edit_message(
            bot,
            chat_id=telegram_id,
            message_id=entry_msg_id,
            text=text,
            reply_markup=_cancel_only_keyboard(),
        )

    @parent.message(FlightRescheduleSG.waiting_input, F.text)
    @inject
    async def stage1_llm_input(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        if ctx.llm_failed:
            await state.clear()
            card = await card_fetcher.fetch_card(
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
            )
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_final_new_render(
                bot,
                ctx.telegram_id,
                card=card,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.update_data(
            reason_short_ru=ctx.short_ru,
            reason_short_uz=ctx.short_uz,
            reason_full_ru=ctx.full_ru,
            reason_full_uz=ctx.full_uz,
        )
        await state.set_state(FlightRescheduleSG.waiting_date)
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        kb = await calendar.start_calendar()
        kb.inline_keyboard.append(
            [
                InlineKeyboardButton(
                    text=SubFinalNewTemplates.btn_back(),
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        )
        preview = ctx.short_uz if lang == "uz" else ctx.short_ru
        await edit_message(
            bot,
            chat_id=ctx.telegram_id,
            message_id=ctx.entry_msg_id,
            text=f"{SubFinalNewTemplates.body()}\n«{preview}»",
            reply_markup=kb,
        )

    @parent.callback_query(
        StateFilter(FlightRescheduleSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def on_date_selected(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        rescheduler: FromDishka[FlightRescheduler],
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
        data = await state.get_data()
        contact_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        telegram_id = cb.from_user.id
        short_ru = str(data.get("reason_short_ru", ""))
        short_uz = str(data.get("reason_short_uz", ""))
        full_ru = str(data.get("reason_full_ru", ""))
        full_uz = str(data.get("reason_full_uz", ""))
        await state.clear()
        await rescheduler.reschedule_flight(
            contact_id=contact_id,
            telegram_id=telegram_id,
            new_date=chosen.date(),
            short_ru=short_ru,
            short_uz=short_uz,
            full_ru=full_ru,
            full_uz=full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card2,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(FlightRescheduleSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def date_cancel(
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
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_final_new_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(FlightRescheduleSG.waiting_input),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def input_cancel(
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
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_final_new_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["FlightRescheduleSG", "create_flight_reschedule_router"]
