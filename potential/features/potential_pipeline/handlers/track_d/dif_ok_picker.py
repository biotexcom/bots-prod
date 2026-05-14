"""[✅ Уколола] → DatePicker → mark_dif_injected (Phase S16c)."""

from __future__ import annotations

from datetime import date

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.calendar import CalendarCallback
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts
from potential.errors import DifEventAlreadyExists, DifWriteError
from potential.features.potential_pipeline.callbacks import (
    TrackDSub,
    TrackDSubAction,
)
from potential.features.potential_pipeline.handlers.track_d.states import DifOkSG
from potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_dif import (
    fire_and_forget_sub_dif_render,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.services.protocols import CardFetcher, DifInjector

logger = structlog.get_logger(__name__)


async def handle_dif_ok_save(
    *,
    contact_id: int,
    telegram_id: int,
    dif_date: date,
    entry_msg_id: int,
    injector: DifInjector,
    card_fetcher: CardFetcher,
    bot: Bot,
    settings: Settings,
    callback_answer: CallbackAnswer | None = None,
) -> None:
    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    previous_coke = card.track_a.coke_event_id
    try:
        await injector.mark_dif_injected(
            contact_id=contact_id,
            telegram_id=telegram_id,
            dif_date=dif_date,
            previous_coke_event_id=previous_coke,
        )
    except DifEventAlreadyExists:
        logger.info(
            "dif_ok_already_injected",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        if callback_answer is not None:
            callback_answer.text = MainCardTemplates.popup_finale_already_done()
        card_err = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card_err,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )
        return
    except DifWriteError:
        logger.exception(
            "dif_ok_write_error",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        if callback_answer is not None:
            callback_answer.text = MainCardTemplates.popup_save_failed_retry()
        card_err = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card_err,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )
        return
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
        "dif_injected_saved",
        telegram_id=telegram_id,
        contact_id=contact_id,
        dif_date=dif_date.isoformat(),
    )


async def enter_dif_ok_picker(
    cb: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    *,
    card_fetcher: CardFetcher,
    from_main: bool = False,
) -> None:
    assert cb.from_user is not None
    assert cb.bot is not None
    assert cb.message is not None
    telegram_id = cb.from_user.id
    entry_msg_id = cb.message.message_id
    await state.update_data(
        contact_id=contact_id,
        entry_msg_id=entry_msg_id,
        from_main=from_main,
    )
    await state.set_state(DifOkSG.waiting_date)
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
    header_block = build_flow_screen_text(
        card=card,
        track_context="dif",
    )
    text = f"{header_block}\n\n{FlowPrompts.date_picker()}"
    await edit_message(
        cb.bot,
        chat_id=telegram_id,
        message_id=entry_msg_id,
        text=text,
        reply_markup=kb,
    )
    logger.info(
        "dif_ok_picker_entered",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )


def create_dif_ok_router() -> Router:
    parent = Router(name="dif_ok_picker")

    @parent.callback_query(TrackDSub.filter(F.action == TrackDSubAction.DIF_OK))
    @inject
    async def on_entry(
        cb: CallbackQuery,
        callback_data: TrackDSub,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        await enter_dif_ok_picker(
            cb,
            state,
            callback_data.contact_id,
            card_fetcher=card_fetcher,
        )

    @parent.callback_query(
        StateFilter(DifOkSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def on_date_selected(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        injector: FromDishka[DifInjector],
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
        await handle_dif_ok_save(
            contact_id=contact_id,
            telegram_id=telegram_id,
            dif_date=chosen.date(),
            entry_msg_id=entry_msg_id,
            injector=injector,
            card_fetcher=card_fetcher,
            bot=bot,
            settings=settings,
        )

    @parent.callback_query(
        StateFilter(DifOkSG.waiting_date),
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
        from_main = bool(data.get("from_main", False))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if from_main:
            fire_and_forget_card_render(
                bot,
                telegram_id,
                card,
                msg_id=entry_msg_id,
                webapp_url=settings.call.webapp_url,
            )
        else:
            fire_and_forget_sub_dif_render(
                bot,
                telegram_id,
                card=card,
                msg_id=entry_msg_id,
            )

    return parent


__all__ = [
    "DifOkSG",
    "create_dif_ok_router",
    "enter_dif_ok_picker",
    "handle_dif_ok_save",
]
