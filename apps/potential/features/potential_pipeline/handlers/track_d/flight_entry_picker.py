"""[✈️ Вылет] entry from main card → calendar → reschedule_flight (Bug 7)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.handlers.track_d.states import (
    FlightEntrySG,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.services.protocols import CardFetcher, FlightRescheduler
from libs.core.config import Settings
from libs.core.i18n import _lang_var
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.telegram.calendar import CalendarCallback
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)


async def enter_flight_entry_picker(
    cb: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    *,
    card_fetcher: CardFetcher,
) -> None:
    assert cb.from_user is not None
    assert cb.bot is not None
    assert cb.message is not None
    telegram_id = cb.from_user.id
    entry_msg_id = cb.message.message_id
    await state.update_data(contact_id=contact_id, entry_msg_id=entry_msg_id)
    await state.set_state(FlightEntrySG.waiting_date)
    lang = _lang_var.get()
    calendar = build_calendar(lang)
    kb = await calendar.start_calendar()
    kb.inline_keyboard.append(
        [
            styled_button(
                FlowPrompts.calendar_cancel_label(),
                FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                style="primary",
            ),
        ],
    )
    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    header_block = build_flow_screen_text(card=card, track_context="flight")
    text = f"{header_block}\n\n{ActionPrompts.flight_entry_date()}"
    await edit_message(
        cb.bot,
        chat_id=telegram_id,
        message_id=entry_msg_id,
        text=text,
        reply_markup=kb,
    )
    logger.info(
        "flight_entry_picker_entered",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )


def create_flight_entry_router() -> Router:
    parent = Router(name="flight_entry_picker")

    @parent.callback_query(
        StateFilter(FlightEntrySG.waiting_date),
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
        await state.clear()
        await rescheduler.reschedule_flight(
            contact_id=contact_id,
            telegram_id=telegram_id,
            new_date=chosen.date(),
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
        logger.info(
            "flight_entry_rescheduled",
            telegram_id=telegram_id,
            contact_id=contact_id,
            flight_date=chosen.date().isoformat(),
        )

    @parent.callback_query(
        StateFilter(FlightEntrySG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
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
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )

    return parent


__all__ = ["FlightEntrySG", "create_flight_entry_router", "enter_flight_entry_picker"]
