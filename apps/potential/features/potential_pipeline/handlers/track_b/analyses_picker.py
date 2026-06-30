"""DatePickerFlow instance for analysis appointment scheduling.

Serves BOTH:
- Initial scheduling (`is_retake=False`) -- entered via dispatcher when
  Track B is EMPTY/CLOSED_*.
- Retake (`is_retake=True`) -- entered via sub-treatment's [🧪 Пересдача]
  button (Task 16).

Entry: NOT a CallbackData filter -- callers explicitly call
`enter_analyses_picker(callback, state, contact_id, is_retake, ...)`.
The parent router owns day-select + CANCEL via @inject (S4b contract).
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
)
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.handlers.track_b.program_choice import (
    enter_program_choice,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
    make_flow_screen_builder,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    SubAnalysesWaitingTemplates,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.services.protocols import (
    AnalysesAppointmentSaver,
    CardFetcher,
    ProgramTypeSetter,
)
from libs.core.config import Settings
from libs.core.i18n import _lang_var
from libs.flows.date_picker import (
    DatePickerConfig,
    build_calendar,
    build_date_context,
    create_date_picker_router,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.telegram.calendar import CalendarCallback
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)


class AnalysesPickerSG(StatesGroup):
    waiting_date = State()


class _NeverEntry(Filter):
    """Entry happens via `enter_analyses_picker`, never via a filter."""

    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


async def enter_analyses_picker(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    is_retake: bool,
    previous_treatment_event_id: int | None = None,
    card: PotentialCardData | None = None,
    program_type: str | None = None,
) -> None:
    """Switch the card message into the DatePicker calendar.

    Called by:
    - Track B dispatcher for EMPTY/CLOSED_* states (is_retake=False).
    - Sub-treatment retake handler (is_retake=True) with treatment event id.
    """
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None

    lang = _lang_var.get()
    calendar = build_calendar(lang)
    kb = await calendar.start_calendar()
    kb.inline_keyboard.append(
        [
            InlineKeyboardButton(
                text=SubAnalysesWaitingTemplates.btn_cancel_step(),
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ],
    )
    thread_id = getattr(callback.message, "message_thread_id", None) or 0
    if is_retake and previous_treatment_event_id is not None:
        await state.update_data(
            contact_id=contact_id,
            entry_thread_id=thread_id,
            entry_msg_id=callback.message.message_id,
            is_retake=is_retake,
            previous_treatment_event_id=previous_treatment_event_id,
        )
    else:
        await state.update_data(
            contact_id=contact_id,
            entry_thread_id=thread_id,
            entry_msg_id=callback.message.message_id,
            is_retake=is_retake,
        )
    await state.set_state(AnalysesPickerSG.waiting_date)
    if card is not None:
        header = build_flow_screen_text(
            card=card,
            track_context="analyses",
            program_type=program_type,
        )
        title = f"{header}\n\n{ActionPrompts.analyses_appointment_date()}"
    else:
        title = (
            SubAnalysesWaitingTemplates.picker_title_retake()
            if is_retake
            else SubAnalysesWaitingTemplates.picker_title_initial()
        )
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=title,
        reply_markup=kb,
    )
    logger.info(
        "analyses_picker_entered",
        telegram_id=callback.from_user.id,
        contact_id=contact_id,
        is_retake=is_retake,
    )


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return SubAnalysesWaitingTemplates.picker_title_initial()


def create_analyses_picker_router() -> Router:
    """FSM constructor + @inject day-select + @inject CANCEL."""
    config = DatePickerConfig(
        states=AnalysesPickerSG,
        entry_filter=_NeverEntry(),
        title_text=_title_text,
        btn_cancel_label=FlowPrompts.calendar_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="analyses"),
    )
    parent = Router(name="analyses_picker")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        StateFilter(AnalysesPickerSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def on_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        saver: FromDishka[AnalysesAppointmentSaver],
        card_fetcher: FromDishka[CardFetcher],
        setter: FromDishka[ProgramTypeSetter],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen is not None
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        data = await state.get_data()
        is_retake = bool(data.get("is_retake", False))
        prev_treatment_id = data.get("previous_treatment_event_id")
        pending_pt = data.get("pending_program_type")
        # Clear FSM before the write so a retried click doesn't double-save.
        await state.clear()
        if pending_pt is not None:
            await setter.set_program_type(
                contact_id=entity_id,
                telegram_id=telegram_id,
                program_type=str(pending_pt),
            )
        await saver.save_analyses_appointment(
            contact_id=entity_id,
            telegram_id=telegram_id,
            appointment_date=chosen.date(),
            is_retake=is_retake,
            previous_treatment_event_id=(
                int(prev_treatment_id) if prev_treatment_id is not None else None
            ),
        )
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(AnalysesPickerSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        telegram_id, entity_id, _msg_id = await build_date_context(cb, state)
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        await enter_program_choice(
            cb,
            state,
            entity_id,
            card_fetcher=card_fetcher,
            program_type=card.contact.program_type,
            settings=settings,
        )

    return parent


__all__ = [
    "AnalysesPickerSG",
    "create_analyses_picker_router",
    "enter_analyses_picker",
]
