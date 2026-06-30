"""[🟢 Сдала] → calendar → save submitted_at → main card (S40 Bug 7)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
    make_flow_screen_builder,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.features.potential_pipeline.render.sub_analyses_waiting import (
    fire_and_forget_sub_analyses_waiting_render,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.services.protocols import AnalysisSubmissionMarker, CardFetcher
from libs.core.config import Settings
from libs.core.i18n import _lang_var
from libs.flows.date_picker import (
    DatePickerConfig,
    build_calendar,
    create_date_picker_router,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.telegram.calendar import CalendarCallback
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)


class AnalysesSubmitSG(StatesGroup):
    waiting_date = State()


class _NeverEntry(Filter):
    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return ActionPrompts.analyses_submit_date()


def create_analyses_submit_router() -> Router:
    config = DatePickerConfig(
        states=AnalysesSubmitSG,
        entry_filter=_NeverEntry(),
        title_text=_title_text,
        btn_cancel_label=FlowPrompts.calendar_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="analyses"),
    )
    parent = Router(name="analyses_submit")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.WAITING_ARRIVED),
    )
    @inject
    async def on_entry(
        cb: CallbackQuery,
        callback_data: TrackBSub,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        contact_id = callback_data.contact_id
        telegram_id = cb.from_user.id

        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        prev = card.analyses.appointment_event_id
        if prev is None:
            logger.warning(
                "analyses_submit_no_active_appointment",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        lang = _lang_var.get()
        cal = build_calendar(lang)
        kb = await cal.start_calendar()
        kb.inline_keyboard.append(
            [
                InlineKeyboardButton(
                    text=FlowPrompts.calendar_cancel_label(),
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        )
        await state.update_data(
            contact_id=contact_id,
            entry_msg_id=cb.message.message_id,
            previous_event_id=prev,
        )
        await state.set_state(AnalysesSubmitSG.waiting_date)
        header = build_flow_screen_text(card=card, track_context="analyses")
        await edit_message(
            cb.bot,
            chat_id=telegram_id,
            message_id=cb.message.message_id,
            text=f"{header}\n\n{ActionPrompts.analyses_submit_date()}",
            reply_markup=kb,
        )
        logger.info(
            "analyses_submit_picker_started",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    @parent.callback_query(
        StateFilter(AnalysesSubmitSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def on_calendar(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        marker: FromDishka[AnalysisSubmissionMarker],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        lang = _lang_var.get()
        cal = build_calendar(lang)
        selected, chosen_dt = await cal.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen_dt is not None
        data = await state.get_data()
        contact_id = int(data["contact_id"])
        telegram_id = cb.from_user.id
        previous_event_id = int(data["previous_event_id"])
        entry_msg_id = int(data["entry_msg_id"])
        await state.clear()
        await marker.mark_analysis_submitted(
            contact_id=contact_id,
            telegram_id=telegram_id,
            previous_event_id=previous_event_id,
            submitted_at=chosen_dt.date(),
        )
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )
        logger.info(
            "analyses_submit_saved_via_picker",
            telegram_id=telegram_id,
            contact_id=contact_id,
            submitted_at=chosen_dt.date().isoformat(),
        )

    @parent.callback_query(
        StateFilter(AnalysesSubmitSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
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
                "analyses_submit_cancel_missing_fsm",
                telegram_id=telegram_id,
            )
            await state.clear()
            return
        await state.set_state(None)
        from apps.potential.services.safe_fetch import safe_fetch_card

        card = await safe_fetch_card(
            card_fetcher,
            contact_id=int(contact_id),
            telegram_id=telegram_id,
        )
        if card is None:
            return
        fire_and_forget_sub_analyses_waiting_render(
            bot,
            telegram_id,
            card=card,
            msg_id=int(entry_msg_id),
        )

    return parent


__all__ = ["AnalysesSubmitSG", "create_analyses_submit_router"]
