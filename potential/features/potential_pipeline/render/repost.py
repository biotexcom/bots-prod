"""Re-post the main card / list as a fresh bottom message (Bug #1).

Used by clutter-generating flows and tab re-entry: instead of editing the card
in place (where it sinks under drafts / pin service messages), delete the old
card + all clutter and post the card anew at the bottom. The new id is persisted
into the single `main_msg_id` field so every later render / navigation edits it,
and is tracked in the /start cleanup list so it is drained on the next /start.
"""

from __future__ import annotations

import contextlib

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.types import InlineKeyboardMarkup

from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
    build_main_card_text,
)
from potential.models.card_data import PotentialCardData
from potential.repositories.redis_potential_session import RedisPotentialSession

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)


async def _delete_then_send_persist(
    bot: Bot,
    session: RedisPotentialSession,
    *,
    telegram_id: int,
    old_msg_id: int,
    clutter_msg_ids: list[int],
    text: str,
    kb: InlineKeyboardMarkup,
) -> int:
    """Delete old + clutter, send `text`/`kb` anew at the bottom, persist the id.

    Delete failures are non-fatal (message may already be gone) — the new
    message still posts. Returns the new message id (already saved as
    `main_msg_id` and tracked for /start cleanup).
    """
    to_delete = [old_msg_id, *clutter_msg_ids] if old_msg_id else list(clutter_msg_ids)
    if to_delete:
        with contextlib.suppress(*_TG_ERRORS):
            await bot.delete_messages(telegram_id, to_delete)

    sent = await bot.send_message(
        chat_id=telegram_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )
    await session.save_main_msg_id(telegram_id, sent.message_id)
    await session.track_cleanup_msg_id(telegram_id, sent.message_id)
    return sent.message_id


async def repost_main_card_fresh(
    bot: Bot,
    session: RedisPotentialSession,
    *,
    telegram_id: int,
    card: PotentialCardData,
    old_msg_id: int,
    clutter_msg_ids: list[int],
    webapp_url: str = "",
    error_banner: str = "",
) -> int:
    """Delete old card + clutter, send the card anew at the bottom, persist id."""
    text = build_main_card_text(card, error_banner=error_banner)
    kb = build_main_card_keyboard(card, webapp_url=webapp_url)
    new_id = await _delete_then_send_persist(
        bot,
        session,
        telegram_id=telegram_id,
        old_msg_id=old_msg_id,
        clutter_msg_ids=clutter_msg_ids,
        text=text,
        kb=kb,
    )
    logger.info(
        "potential_card_reposted",
        telegram_id=telegram_id,
        contact_id=card.contact.id,
        old_msg_id=old_msg_id,
        new_msg_id=new_id,
        clutter_count=len(clutter_msg_ids),
    )
    return new_id


async def repost_list_fresh(
    bot: Bot,
    session: RedisPotentialSession,
    *,
    telegram_id: int,
    old_msg_id: int,
    clutter_msg_ids: list[int],
    text: str,
    kb: InlineKeyboardMarkup,
) -> int:
    """Re-post the LIST (pre-built text+kb) as a fresh bottom message.

    For flows that END on the list (archive / return-to-queue / fly-ok): delete
    their clutter + old message and post the list anew at the bottom.
    """
    new_id = await _delete_then_send_persist(
        bot,
        session,
        telegram_id=telegram_id,
        old_msg_id=old_msg_id,
        clutter_msg_ids=clutter_msg_ids,
        text=text,
        kb=kb,
    )
    logger.info(
        "potential_list_reposted",
        telegram_id=telegram_id,
        old_msg_id=old_msg_id,
        new_msg_id=new_id,
        clutter_count=len(clutter_msg_ids),
    )
    return new_id
