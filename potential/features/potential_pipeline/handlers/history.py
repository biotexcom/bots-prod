"""History sub-card handlers — open / back (Phase S7).

NO router — HISTORY / HISTORY_BACK are PotCard actions and would be caught
by `card_router.PotCard.filter()` first (telegram-features SKILL §"Sub-router
order"). Module exposes plain async functions called inline from
`handle_pot_card_action` via lazy import.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer

from call_bot.repositories.redis_session import RedisTraineeSession
from libs.config import Settings
from potential.features.potential_pipeline.handlers._safe_fetch import safe_fetch_card
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_history import (
    fire_and_forget_history_render,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.services.history_view import is_history_visible

if TYPE_CHECKING:
    from potential.services.protocols import CardFetcher, HistoryFetcher

logger = structlog.get_logger(__name__)


async def handle_pot_history_open(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    *,
    trainee_session: RedisTraineeSession,
    history_fetcher: HistoryFetcher,
) -> None:
    """[📜 История] click — render history sub-card."""
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id

    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        logger.warning("history_open_no_main_msg_id", telegram_id=tid)
        return

    contact_id = await trainee_session.get_current_contact_id(tid)
    if contact_id is None:
        logger.warning("history_open_no_current_contact", telegram_id=tid)
        return

    view = await history_fetcher.fetch_history(
        contact_id=contact_id, telegram_id=tid,
    )
    if view is None:
        callback_answer.text = MainCardTemplates.popup_contact_not_found()
        return

    if not is_history_visible(list(view.card.events)):
        callback_answer.text = MainCardTemplates.popup_history_empty()
        return

    fire_and_forget_history_render(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        card=view.card,
        current_telegram_id=tid,
        trainee_names=view.trainee_names,
    )


async def handle_pot_history_back(
    callback: CallbackQuery,
    *,
    trainee_session: RedisTraineeSession,
    card_fetcher: CardFetcher,
    settings: Settings,
) -> None:
    """[◀ Назад] click on history sub-card — re-render main card."""
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id

    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        return

    contact_id = await trainee_session.get_current_contact_id(tid)
    if contact_id is None:
        return

    card = await safe_fetch_card(
        card_fetcher, contact_id=contact_id, telegram_id=tid,
    )
    if card is None:
        return

    fire_and_forget_card_render(
        callback.bot,
        tid,
        card,
        msg_id=msg_id,
        webapp_url=settings.call.webapp_url,
    )
