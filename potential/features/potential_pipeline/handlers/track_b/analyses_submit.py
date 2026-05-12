"""[✅ Пришла] → DatePicker for result_date → write event (Phase S14 Rule 8)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.common.time import business_today
from libs.flows.date_picker import (
    DatePickerConfig,
    build_calendar,
    build_date_context,
    create_date_picker_router,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.calendar import CalendarCallback
from libs.templates.flows import FlowPrompts
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    fire_and_forget_sub_analyses_waiting_render,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    SubAnalysesWaitingTemplates,
)
from potential.services.protocols import AnalysisSubmissionMarker, CardFetcher

logger = structlog.get_logger(__name__)


class AnalysesSubmittedDateSG(StatesGroup):
    waiting_date = State()


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return SubAnalysesWaitingTemplates.picker_title_result_date()


def create_analyses_submit_router() -> Router:
    config = DatePickerConfig(
        states=AnalysesSubmittedDateSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.WAITING_ARRIVED),
        title_text=_title_text,
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(
            context_ru="Дата сдачи",
            context_uz="Topshirish sanasi",
        ),
    )
    parent = Router(name="analyses_submit")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        StateFilter(AnalysesSubmittedDateSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def on_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        marker: FromDishka[AnalysisSubmissionMarker],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen is not None
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev = card.track_b.appointment_event_id
        if prev is None:
            logger.warning(
                "analyses_submit_no_active_appointment",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await marker.mark_analysis_submitted(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            submitted_at=business_today(),
            result_date=chosen.date(),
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
        )

    @parent.callback_query(
        StateFilter(AnalysesSubmittedDateSG.waiting_date),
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
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_analyses_waiting_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["AnalysesSubmittedDateSG", "create_analyses_submit_router"]
