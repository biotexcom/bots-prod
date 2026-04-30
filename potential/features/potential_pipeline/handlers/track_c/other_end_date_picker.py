"""Stage 2 of [💭 Другое] compound flow: end_date calendar pick.

Stage 1 lives in `other_text_flow.py` and stores `description_*` fields in
FSM data + transitions to `OtherFlowSG.waiting_end_date`. This module
registers the SimpleCalendarCallback handler at that state -- on day-pick
it commits the `action_scheduled(kind=other)` event via `OtherSaver`.

Pre-mortem guards:
- HIGH#2: re-fetch card; if `card.mode != NORMAL` (e.g. card archived
  between stages), surface popup + reset state, no save.
- C2: validate FSM payload (description_ru/uz/lang/contact_id); on missing
  keys -> bilingual session-expired toast + reset state, no save.

CANCEL on `waiting_end_date` -> restore main card (preserve FSM via
`state.set_state(None)`).
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from aiogram_calendar import SimpleCalendarCallback
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from potential.features.potential_pipeline.handlers.track_c.states import (
    OtherFlowSG,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.enums import CardMode
from potential.services.protocols import CardFetcher, OtherSaver

logger = structlog.get_logger(__name__)


async def handle_stage2_calendar_step(
    cb: CallbackQuery,
    callback_data: SimpleCalendarCallback,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    saver: OtherSaver,
    card_fetcher: CardFetcher,
    bot: Bot,
    settings: Settings,
) -> None:
    """Stage 2 calendar handler -- module-level so tests can call directly.

    Doesn't rely on Dishka container; tests pass AsyncMocks for `saver` /
    `card_fetcher` and a MagicMock-ish `bot`.
    """
    lang = _lang_var.get()
    calendar = build_calendar(lang)
    selected, chosen = await calendar.process_selection(cb, callback_data)
    if not selected:
        # Navigation click (prev/next month) -- nothing to do.
        return
    assert cb.from_user is not None
    telegram_id = cb.from_user.id

    data = await state.get_data()
    contact_id_raw = data.get("contact_id")
    entry_msg_id_raw = data.get("entry_msg_id")
    description_ru = data.get("description_ru")
    description_uz = data.get("description_uz")
    description_lang = data.get("description_lang")
    description_normalized_raw = data.get("description_normalized")

    # FSM payload validation (redis C2): if any required key missing ->
    # session-expired toast.
    if (
        contact_id_raw is None
        or entry_msg_id_raw is None
        or description_ru is None
        or description_uz is None
        or description_lang is None
    ):
        callback_answer.text = MainCardTemplates.popup_session_expired()
        logger.info(
            "other_flow_stage2_fsm_expired",
            telegram_id=telegram_id,
        )
        await state.set_state(None)
        return

    contact_id = int(contact_id_raw)
    entry_msg_id = int(entry_msg_id_raw)

    # Stale-contact guard (pre-mortem HIGH#2): re-fetch the card; bail
    # with popup if the card moved to a final mode mid-flow.
    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    if card.mode != CardMode.NORMAL:
        callback_answer.text = MainCardTemplates.popup_state_changed_refresh()
        logger.info(
            "other_flow_stage2_card_state_changed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            mode=card.mode.value,
        )
        await state.set_state(None)
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url or "",
        )
        return

    # PM-S3-4: clear FSM BEFORE business logic (idempotent retries).
    await state.clear()
    description_full_ru = str(data.get("description_full_ru", str(description_ru)))
    description_full_uz = str(data.get("description_full_uz", str(description_uz)))
    await saver.save_waiting_other(
        contact_id=contact_id,
        telegram_id=telegram_id,
        description_ru=str(description_ru),
        description_uz=str(description_uz),
        original_lang="uz" if str(description_lang) == "uz" else "ru",
        normalized_by_llm=bool(description_normalized_raw),
        end_date=chosen.date(),
        full_ru=description_full_ru,
        full_uz=description_full_uz,
    )
    logger.info(
        "other_flow_stage2_committed",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )

    card2 = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    # Re-render main card (which now has track_c == OTHER_ACTIVE);
    # next click on [💭 Другое] will dispatch into sub-other.
    fire_and_forget_card_render(
        bot,
        telegram_id,
        card2,
        msg_id=entry_msg_id,
        webapp_url=settings.call.webapp_url or "",
    )


def create_other_end_date_picker_router() -> Router:
    """SimpleCalendarCallback handler for stage 2 + CANCEL handler."""
    parent = Router(name="other_end_date_picker")

    @parent.callback_query(
        StateFilter(OtherFlowSG.waiting_end_date),
        SimpleCalendarCallback.filter(),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        saver: FromDishka[OtherSaver],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        await handle_stage2_calendar_step(
            cb,
            callback_data,
            callback_answer,
            state,
            saver=saver,
            card_fetcher=card_fetcher,
            bot=bot,
            settings=settings,
        )

    @parent.callback_query(
        StateFilter(OtherFlowSG.waiting_end_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        # PM-S4-3: preserve FSM data so a subsequent flow re-uses contact_id.
        await state.set_state(None)
        if entity_id == 0 or entry_msg_id == 0:
            logger.warning(
                "other_flow_stage2_cancel_missing_fsm",
                telegram_id=telegram_id,
            )
            return
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url or "",
        )

    return parent


__all__ = [
    "create_other_end_date_picker_router",
    "handle_stage2_calendar_step",
]
