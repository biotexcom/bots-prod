"""DatePickerFlow for [📅 Перенести] from sub-period (reschedule waiting)."""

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
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.render.sub_period import (
    fire_and_forget_sub_period_render,
)
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodWaitingTemplates,
)
from potential.services.protocols import CardFetcher, PeriodReschedule

logger = structlog.get_logger(__name__)


class PeriodReschedulePickerSG(StatesGroup):
    waiting_date = State()


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return PeriodWaitingTemplates.picker_title()


def create_period_reschedule_router() -> Router:
    config = DatePickerConfig(
        states=PeriodReschedulePickerSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.WAITING_RESCHEDULE),
        title_text=_title_text,
        btn_cancel_label=PeriodWaitingTemplates.btn_cancel_step(),
    )
    parent = Router(name="period_reschedule_picker")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        StateFilter(PeriodReschedulePickerSG.waiting_date),
        SimpleCalendarCallback.filter(),
    )
    @inject
    async def on_calendar_step(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
        state: FSMContext,
        reschedule: FromDishka[PeriodReschedule],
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
        prev = card.track_a.waiting_event_id
        if prev is None:
            logger.warning(
                "reschedule_no_active_waiting",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await reschedule.reschedule_waiting(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            new_expected_date=chosen.date(),
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_period_render(
            bot,
            telegram_id,
            contact=card2.contact,
            state=card2.track_a,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(PeriodReschedulePickerSG.waiting_date),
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
        fire_and_forget_sub_period_render(
            bot,
            telegram_id,
            contact=card.contact,
            state=card.track_a,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["PeriodReschedulePickerSG", "create_period_reschedule_router"]
