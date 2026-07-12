"""[✅ Подходит] donor verdict — DatePicker single-stage flow.

Trainee picks the date the 2nd doctor should respond by. SAVE writes
analysis_donor_result(verdict='ok', donor_expected_at). No LLM, no text input.
CANCEL re-renders sub_donor_verdict (preserves FSM data per handlers-potential.md §33).

Follows the analyses_picker.py pattern: manual FSM entry via
`enter_donor_verdict_picker`, calendar router via `create_date_picker_router`,
@inject day-select + @inject CANCEL.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import date

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
    make_flow_screen_builder,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render as _fire_card_render_default,
)
from apps.potential.features.potential_pipeline.render.sub_donor_verdict import (
    fire_and_forget_sub_donor_verdict_render as _fire_sub_render_default,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    DonorVerdictOkTemplates,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.services.protocols import (
    CardFetcher,
    DonorVerdictRecorder,
    ProgramTypeSetter,
)
from libs.core.config import Settings
from libs.core.i18n import _lang_var
from libs.flows.date_picker import (
    DatePickerConfig,
    build_calendar,
    create_date_picker_router,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.telegram.calendar import CalendarCallback
from libs.telegram.edit_message import edit_message as _edit_message_default
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)


class DonorVerdictOkSG(StatesGroup):
    waiting_date = State()


class _NeverEntry(Filter):
    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


async def enter_donor_verdict_picker(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    previous_event_id: int,
    *,
    card: PotentialCardData | None = None,
    edit_message: Callable[..., Awaitable[None]] = _edit_message_default,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None

    lang = _lang_var.get()
    calendar = build_calendar(lang)
    kb = await calendar.start_calendar()
    kb.inline_keyboard.append(
        [
            InlineKeyboardButton(
                text=DonorVerdictOkTemplates.btn_cancel(),
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ],
    )
    thread_id = getattr(callback.message, "message_thread_id", None) or 0
    await state.update_data(
        contact_id=contact_id,
        previous_event_id=previous_event_id,
        entry_thread_id=thread_id,
        entry_msg_id=callback.message.message_id,
    )
    await state.set_state(DonorVerdictOkSG.waiting_date)
    if card is not None:
        title = (
            f"{build_flow_screen_text(card=card, track_context='doctor_2nd')}"
            f"\n\n{ActionPrompts.donor_verdict_ok_date()}"
        )
    else:
        title = DonorVerdictOkTemplates.picker_title()
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=title,
        reply_markup=kb,
    )
    logger.info(
        "donor_verdict_ok_picker_entered",
        telegram_id=callback.from_user.id,
        contact_id=contact_id,
        previous_event_id=previous_event_id,
    )


async def handle_donor_verdict_ok_save(  # noqa: PLR0913
    telegram_id: int,
    state: FSMContext,
    chosen_date: date,
    *,
    recorder: DonorVerdictRecorder,
    setter: ProgramTypeSetter,
    card_fetcher: CardFetcher,
    bot: Bot,
    fire_and_forget_card_render: Callable[..., None] = _fire_card_render_default,
    settings: Settings | None = None,
) -> None:
    data = await state.get_data()
    entity_id = int(data.get("contact_id", 0))
    previous_event_id = int(data.get("previous_event_id", 0))
    entry_msg_id = int(data.get("entry_msg_id", 0))
    await state.clear()
    await recorder.record_donor_verdict(
        contact_id=entity_id,
        telegram_id=telegram_id,
        previous_event_id=previous_event_id,
        verdict="ok",
        donor_expected_at=chosen_date,
    )
    await setter.apply_donor_ok_program(
        contact_id=entity_id,
        telegram_id=telegram_id,
    )
    card = await card_fetcher.fetch_card(
        contact_id=entity_id,
        telegram_id=telegram_id,
    )
    webapp_url = ""
    if settings is not None:
        webapp_url = settings.call.webapp_url or ""
    fire_and_forget_card_render(
        bot,
        telegram_id,
        card,
        msg_id=entry_msg_id,
        webapp_url=webapp_url,
    )
    logger.info(
        "donor_verdict_ok_saved",
        telegram_id=telegram_id,
        contact_id=entity_id,
        donor_expected_at=chosen_date.isoformat(),
        event_id=previous_event_id,
    )


async def handle_donor_verdict_ok_cancel(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
    bot: Bot,
    fire_and_forget_sub_donor_verdict_render: Callable[
        ..., None
    ] = _fire_sub_render_default,
) -> None:
    assert callback.from_user is not None
    data = await state.get_data()
    telegram_id = callback.from_user.id
    entity_id = int(data.get("contact_id", 0))
    entry_msg_id = int(data.get("entry_msg_id", 0))
    await state.set_state(None)
    card = await card_fetcher.fetch_card(
        contact_id=entity_id,
        telegram_id=telegram_id,
    )
    fire_and_forget_sub_donor_verdict_render(
        bot,
        telegram_id,
        card=card,
        msg_id=entry_msg_id,
    )
    logger.info(
        "donor_verdict_ok_cancelled",
        telegram_id=telegram_id,
        contact_id=entity_id,
    )


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return DonorVerdictOkTemplates.picker_title()


def create_donor_verdict_ok_router() -> Router:
    config = DatePickerConfig(
        states=DonorVerdictOkSG,
        entry_filter=_NeverEntry(),
        title_text=_title_text,
        btn_cancel_label=FlowPrompts.calendar_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="doctor_2nd"),
    )
    parent = Router(name="donor_verdict_ok")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        StateFilter(DonorVerdictOkSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def on_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        recorder: FromDishka[DonorVerdictRecorder],
        setter: FromDishka[ProgramTypeSetter],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen is not None
        await handle_donor_verdict_ok_save(
            cb.from_user.id,
            state,
            chosen.date(),
            recorder=recorder,
            setter=setter,
            card_fetcher=card_fetcher,
            bot=bot,
            settings=settings,
        )

    @parent.callback_query(
        StateFilter(DonorVerdictOkSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        await handle_donor_verdict_ok_cancel(
            cb,
            state,
            card_fetcher=card_fetcher,
            bot=bot,
        )

    return parent


__all__ = [
    "DonorVerdictOkSG",
    "create_donor_verdict_ok_router",
    "enter_donor_verdict_picker",
    "handle_donor_verdict_ok_cancel",
    "handle_donor_verdict_ok_save",
]
