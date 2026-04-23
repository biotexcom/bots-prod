"""Tab-switch handler: trainee taps 📞 Обзвон → switch to obzvon surface (Phase S5b).

Registered in the TRAINEE router because the user lands on the obzvon surface
(contact card or batch list). Zero cross-imports to `potential/`.
"""

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.render_batch import (
    build_batch_keyboard,
    format_batch_text,
)
from call_bot.features.trainee.render_card import (
    build_card_keyboard,
    format_card_text,
)
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.protocols import CardDataFetcher
from libs.config import Settings
from libs.i18n import _lang_var
from libs.templates.main_keyboard import OBZVON_LABELS

logger = structlog.get_logger(__name__)


async def _render_card_for_tab_switch(
    *,
    tid: int,
    contact_id: int,
    card_fetcher: CardDataFetcher,
    settings: Settings,
) -> tuple[str, InlineKeyboardMarkup] | None:
    """Fetch card + build content. Returns None if contact is gone."""
    data = None
    try:
        data = await card_fetcher.get_card_data(tid, contact_id)
    except* ContactNotFoundError:
        data = None
    if data is None:
        return None

    _lang_var.set(data.call_state.lang)
    text, flags = format_card_text(
        data.contact,
        data.call_state,
        data.contact.disposition,
        phones=data.phones,
    )
    parts = [text]
    if flags.calling_text:
        parts.append(flags.calling_text)
    if flags.result_text:
        parts.append(flags.result_text)
    if flags.selected_disposition:
        parts.append(flags.selected_disposition)
    return "\n\n".join(parts), build_card_keyboard(
        data.contact.id, flags, webapp_url=settings.call.webapp_url
    )


async def _render_batch_for_tab_switch(
    *,
    tid: int,
    trainee_session: RedisTraineeSession,
    call_state: RedisCallState,
    settings: Settings,
) -> tuple[str, InlineKeyboardMarkup] | None:
    batch = await trainee_session.get_batch(tid)
    if not batch:
        return None
    states = await call_state.get_batch_states(tid, batch)
    text, flags = format_batch_text(batch, states)
    kb = build_batch_keyboard(
        batch, states, flags.all_processed, webapp_url=settings.call.webapp_url
    )
    return text, kb


def create_tab_switch_to_obzvon_router() -> Router:
    router = Router(name="trainee_tab_switch_to_obzvon")

    @router.message(F.text.in_(OBZVON_LABELS))
    @inject
    async def on_switch(
        message: Message,
        state: FSMContext,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        card_fetcher: FromDishka[CardDataFetcher],
        main_msg: FromDishka[MainMessageService],
        settings: FromDishka[Settings],
    ) -> None:
        assert message.from_user is not None
        tid = message.from_user.id

        main_msg_id = await trainee_session.get_main_msg_id(tid)
        if main_msg_id is None:
            logger.warning("tab_switch_no_main_msg", telegram_id=tid)
            return

        # Abandon any mid-FSM flow — tab-switch is decisive (PM-S5b-5).
        await state.clear()

        current = await trainee_session.get_current_contact_id(tid)
        content: tuple[str, InlineKeyboardMarkup] | None = None
        rendered = "batch"
        if current is not None:
            content = await _render_card_for_tab_switch(
                tid=tid,
                contact_id=current,
                card_fetcher=card_fetcher,
                settings=settings,
            )
            if content is None:
                # Contact vanished — clear and fall through to batch.
                await trainee_session.save_current_contact_id(tid, None)
            else:
                rendered = "card"

        if content is None:
            content = await _render_batch_for_tab_switch(
                tid=tid,
                trainee_session=trainee_session,
                call_state=call_state,
                settings=settings,
            )
        if content is None:
            logger.warning("tab_switch_obzvon_no_batch", telegram_id=tid)
            return

        content_text, content_kb = content
        await main_msg.render_main(
            tid,
            active_tab="obzvon",
            main_msg_id=main_msg_id,
            content_text=content_text,
            content_kb=content_kb,
        )
        logger.info(
            "tab_switched_to_obzvon", telegram_id=tid, rendered=rendered
        )

    return router
