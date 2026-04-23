"""Coordinator for the single main-message + persistent reply-keyboard (S5b).

TELEGRAM CONSTRAINT: a single message can attach EITHER InlineKeyboardMarkup
OR ReplyKeyboardMarkup, never both. `editMessageReplyMarkup` cannot set a
ReplyKeyboard (it's a chat-level, send-time-only attachment). Therefore:
- Main message = send with InlineKeyboardMarkup (carries the batch/card/list
  buttons), editable via `editMessageText` across the session.
- Keyboard anchor = separate message sent with ReplyKeyboardMarkup. Installs
  or replaces the chat-level reply-keyboard.

Previous anchor is deleted on every new anchor send, to keep the chat clean.

Used ONLY at:
- `/start` (install_initial_keyboard)
- tab-switch handlers (render_main with new active_tab)
NOT used by feature render functions — they keep calling edit_message directly.
"""

from __future__ import annotations

import contextlib
from typing import Final

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.types import InlineKeyboardMarkup

from call_bot.repositories.redis_session import RedisTraineeSession
from libs.telegram.edit_message import edit_message
from libs.templates.main_keyboard import ActiveTab, main_reply_keyboard

logger = structlog.get_logger(__name__)

# Minimal neutral text the keyboard-anchor message carries. "☰" is visible but
# doesn't convey stale state; the user reads the main message, not the anchor.
_ANCHOR_TEXT: Final[str] = "☰"


class MainMessageService:
    """Owns the main-message + reply-keyboard contract."""

    _bot: Bot
    _session: RedisTraineeSession
    __slots__ = ("_bot", "_session")

    def __init__(self, session: RedisTraineeSession, bot: Bot) -> None:
        self._session = session
        self._bot = bot

    async def _install_anchor(
        self, telegram_id: int, active_tab: ActiveTab
    ) -> None:
        """Send anchor message carrying the new reply-keyboard; delete previous anchor."""
        new_anchor = await self._bot.send_message(
            chat_id=telegram_id,
            text=_ANCHOR_TEXT,
            reply_markup=main_reply_keyboard(active_tab),
        )
        prev_anchor = await self._session.get_keyboard_anchor_msg_id(telegram_id)
        if prev_anchor is not None:
            # Narrow suppression: only "message already gone" states.
            # TelegramNetworkError / TelegramServerError propagate — they're real transients.
            with contextlib.suppress(
                TelegramBadRequest, TelegramNotFound, TelegramForbiddenError
            ):
                await self._bot.delete_message(telegram_id, prev_anchor)
        await self._session.save_keyboard_anchor_msg_id(
            telegram_id, new_anchor.message_id
        )

    async def render_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab,
        main_msg_id: int,
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
    ) -> None:
        """Edit the main message and (only on tab change) re-install the anchor."""
        await edit_message(
            self._bot,
            chat_id=telegram_id,
            message_id=main_msg_id,
            text=content_text,
            reply_markup=content_kb,
        )

        prev_tab = await self._session.get_active_tab(telegram_id)
        if prev_tab == active_tab:
            return

        await self._install_anchor(telegram_id, active_tab)
        await self._session.save_active_tab(telegram_id, active_tab)
        logger.info(
            "active_tab_flipped",
            telegram_id=telegram_id,
            from_tab=prev_tab,
            to_tab=active_tab,
        )

    async def install_initial_keyboard(
        self,
        telegram_id: int,
        *,
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
    ) -> int:
        """First-/start: anchor + main message, save ids, active_tab=obzvon."""
        await self._install_anchor(telegram_id, "obzvon")
        main_msg = await self._bot.send_message(
            chat_id=telegram_id,
            text=content_text,
            reply_markup=content_kb,
        )
        await self._session.save_main_msg_id(telegram_id, main_msg.message_id)
        await self._session.save_active_tab(telegram_id, "obzvon")
        logger.info(
            "main_message_installed",
            telegram_id=telegram_id,
            main_msg_id=main_msg.message_id,
        )
        return main_msg.message_id
