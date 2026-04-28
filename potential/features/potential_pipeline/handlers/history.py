"""History sub-card handlers — open / back.

No router. HISTORY / HISTORY_BACK are PotCard actions caught by card_router
first; both helpers are called inline from handle_pot_card_action via lazy
import. Phase S10: `contact_id` is supplied by the caller (resolved from
`RedisPotentialSession.opened_contact_id`) instead of being read from FSM —
see `docs/potential/architecture.md §20`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer

from call_bot.repositories.redis_session import RedisTraineeSession
from libs.config import Settings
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
from potential.services.safe_fetch import safe_fetch_card

if TYPE_CHECKING:
    from potential.services.protocols import CardFetcher, HistoryFetcher

logger = structlog.get_logger(__name__)


async def handle_pot_history_open(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    *,
    contact_id: int,
    trainee_session: RedisTraineeSession,
    history_fetcher: HistoryFetcher,
) -> None:
    """[📜 История] click — render history sub-card.

    `contact_id` is resolved by `handle_pot_card_action` from
    `RedisPotentialSession.opened_contact_id`; FSM `state` is no longer
    consulted here (Phase S10).
    """
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id

    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        logger.warning("history_open_no_main_msg_id", telegram_id=tid)
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return

    view = await history_fetcher.fetch_history(
        contact_id=contact_id,
        telegram_id=tid,
    )
    if view is None:
        callback_answer.text = MainCardTemplates.popup_contact_not_found()
        return

    if not is_history_visible(view.card.events):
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
    callback_answer: CallbackAnswer,
    *,
    contact_id: int,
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
        logger.warning("history_back_no_main_msg_id", telegram_id=tid)
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return

    card = await safe_fetch_card(
        card_fetcher,
        contact_id=contact_id,
        telegram_id=tid,
    )
    if card is None:
        callback_answer.text = MainCardTemplates.popup_contact_not_found()
        return

    fire_and_forget_card_render(
        callback.bot,
        tid,
        card,
        msg_id=msg_id,
        webapp_url=settings.call.webapp_url,
    )
