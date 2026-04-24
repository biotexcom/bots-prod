"""DatePickerFlow for [📅 Перенести] from sub-analyses-waiting (Phase S5)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery
from aiogram_calendar import SimpleCalendarCallback
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.flows.date_picker import (
    DatePickerConfig,
    build_calendar,
    build_date_context,
    create_date_picker_router,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    fire_and_forget_sub_analyses_waiting_render,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    SubAnalysesWaitingTemplates,
)
from potential.services.protocols import AnalysesRescheduler, CardFetcher

logger = structlog.get_logger(__name__)


class AnalysesReschedulePickerSG(StatesGroup):
    waiting_date = State()


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return SubAnalysesWaitingTemplates.picker_title_reschedule()


def create_analyses_reschedule_router() -> Router:
    config = DatePickerConfig(
        states=AnalysesReschedulePickerSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.WAITING_RESCHEDULE),
        title_text=_title_text,
        btn_cancel_label=SubAnalysesWaitingTemplates.btn_cancel_step(),
    )
    parent = Router(name="analyses_reschedule_picker")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        StateFilter(AnalysesReschedulePickerSG.waiting_date),
        SimpleCalendarCallback.filter(),
    )
    @inject
    async def on_calendar_step(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
        state: FSMContext,
        rescheduler: FromDishka[AnalysesRescheduler],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev = card.track_b.appointment_event_id
        if prev is None:
            logger.warning(
                "analyses_reschedule_no_active_appointment",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await rescheduler.reschedule_analyses(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            new_appointment_date=chosen.date(),
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_analyses_waiting_render(
            bot,
            telegram_id,
            contact=card2.contact,
            state=card2.track_b,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(AnalysesReschedulePickerSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        # Preserve FSM data on cancel so the sub-card re-render reads contact_id.
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_analyses_waiting_render(
            bot,
            telegram_id,
            contact=card.contact,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["AnalysesReschedulePickerSG", "create_analyses_reschedule_router"]
