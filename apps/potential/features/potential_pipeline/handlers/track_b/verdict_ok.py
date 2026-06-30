"""[🟢 Всё ок] → DatePicker → record_verdict_ok → main card (S25 Bug 7)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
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
    build_flow_screen_text,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.features.potential_pipeline.render.sub_doctor_1st import (
    fire_and_forget_sub_doctor_1st_render,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.services.protocols import AnalysisVerdictRecorder, CardFetcher
from libs.core.config import Settings
from libs.core.i18n import _lang_var
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.telegram.calendar import CalendarCallback
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)


class VerdictOkSG(StatesGroup):
    waiting_date = State()


def create_verdict_ok_router() -> Router:
    parent = Router(name="verdict_ok")

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.VERDICT_OK),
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
        prev = card.doctor_1st.scheduled_event_id
        if prev is None:
            logger.warning(
                "verdict_ok_no_scheduled_event",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        lang = _lang_var.get()
        cal = build_calendar(lang)
        kb = await cal.start_calendar()
        kb.inline_keyboard.append(
            [
                styled_button(
                    FlowPrompts.calendar_cancel_label(),
                    FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                    style="primary",
                ),
            ],
        )
        await state.update_data(
            contact_id=contact_id,
            entry_msg_id=cb.message.message_id,
            previous_event_id=prev,
        )
        await state.set_state(VerdictOkSG.waiting_date)
        header = build_flow_screen_text(card=card, track_context="doctor_1st")
        await edit_message(
            cb.bot,
            chat_id=telegram_id,
            message_id=cb.message.message_id,
            text=f"{header}\n\n{ActionPrompts.verdict_ok_date()}",
            reply_markup=kb,
        )
        logger.info(
            "verdict_ok_picker_started",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    @parent.callback_query(
        StateFilter(VerdictOkSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def on_calendar(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        recorder: FromDishka[AnalysisVerdictRecorder],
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
        verdict_date = chosen_dt.date()
        await recorder.record_verdict_ok(
            contact_id=contact_id,
            telegram_id=telegram_id,
            previous_event_id=previous_event_id,
            verdict_date=verdict_date,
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
            "verdict_ok_saved_via_picker",
            telegram_id=telegram_id,
            contact_id=contact_id,
            verdict_date=verdict_date.isoformat(),
        )

    @parent.callback_query(
        StateFilter(VerdictOkSG.waiting_date),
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
        contact_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_doctor_1st_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["VerdictOkSG", "create_verdict_ok_router"]
