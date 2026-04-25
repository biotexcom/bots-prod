"""DatePickerFlow for [📅 Перенести] from sub-other (Phase S6 Phase 4)."""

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
    TrackCSub,
    TrackCSubAction,
)
from potential.features.potential_pipeline.render.sub_other import (
    fire_and_forget_sub_other_render,
)
from potential.features.potential_pipeline.templates.track_c import (
    SubOtherTemplates,
)
from potential.services.protocols import CardFetcher, OtherRescheduler

logger = structlog.get_logger(__name__)


class OtherReschedulePickerSG(StatesGroup):
    waiting_date = State()


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return SubOtherTemplates.picker_title_reschedule()


def create_other_reschedule_router() -> Router:
    config = DatePickerConfig(
        states=OtherReschedulePickerSG,
        entry_filter=TrackCSub.filter(
            F.action == TrackCSubAction.OTHER_RESCHEDULE,
        ),
        title_text=_title_text,
        btn_cancel_label=SubOtherTemplates.btn_cancel_step(),
    )
    parent = Router(name="other_reschedule_picker")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        StateFilter(OtherReschedulePickerSG.waiting_date),
        SimpleCalendarCallback.filter(),
    )
    @inject
    async def on_calendar_step(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
        state: FSMContext,
        rescheduler: FromDishka[OtherRescheduler],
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
        prev = card.track_c.other_event_id
        if prev is None:
            logger.warning(
                "other_reschedule_no_active_other",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            await state.clear()
            return
        # PM-S3-4: clear FSM before business logic.
        await state.clear()
        await rescheduler.reschedule_other(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            new_end_date=chosen.date(),
        )
        logger.info(
            "other_rescheduled_committed",
            telegram_id=telegram_id,
            contact_id=entity_id,
            previous_event_id=prev,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_other_render(
            bot,
            telegram_id,
            contact_id=card2.contact.id,
            contact_name=card2.contact.name or "",
            state=card2.track_c,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(OtherReschedulePickerSG.waiting_date),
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
        # PM-S4-3: preserve FSM data so sub-other re-render can read contact_id.
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_other_render(
            bot,
            telegram_id,
            contact_id=card.contact.id,
            contact_name=card.contact.name or "",
            state=card.track_c,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["OtherReschedulePickerSG", "create_other_reschedule_router"]
