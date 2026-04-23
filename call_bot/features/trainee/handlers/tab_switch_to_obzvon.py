"""Tab-switch: trainee taps 📞 Обзвон → render contact card or batch list.

Owned by the TRAINEE router (zero cross-imports to `potential/`).
"""

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.render_batch import build_batch_content
from call_bot.features.trainee.render_card import build_card_content
from call_bot.features.trainee.templates import BatchListTemplates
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
    """Fetch card + build content. Returns None if the contact has vanished."""
    data = None
    try:
        data = await card_fetcher.get_card_data(tid, contact_id)
    except* ContactNotFoundError:
        logger.warning(
            "tab_switch_card_vanished",
            telegram_id=tid,
            contact_id=contact_id,
        )
        data = None
    if data is None:
        return None
    _lang_var.set(data.call_state.lang)
    return build_card_content(data, webapp_url=settings.call.webapp_url)


async def _render_batch_for_tab_switch(
    *,
    tid: int,
    trainee_session: RedisTraineeSession,
    call_state: RedisCallState,
    settings: Settings,
) -> tuple[str, InlineKeyboardMarkup]:
    """Fetch batch + build content. Falls back to empty-batch placeholder."""
    batch = await trainee_session.get_batch(tid)
    if not batch:
        return (
            BatchListTemplates.batch_empty(),
            InlineKeyboardMarkup(inline_keyboard=[]),
        )
    states = await call_state.get_batch_states(tid, batch)
    return build_batch_content(batch, states, webapp_url=settings.call.webapp_url)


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

        # Tab switch abandons any half-finished FSM flow — fresh surface.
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
