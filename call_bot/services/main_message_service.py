"""Main-message + persistent reply-keyboard coordinator.

Telegram constraint: a message can attach EITHER `InlineKeyboardMarkup` OR
`ReplyKeyboardMarkup`, never both. `editMessageReplyMarkup` cannot set a
ReplyKeyboard (it's a chat-level, send-time-only attachment). Hence:
- Main message carries `InlineKeyboardMarkup` (batch/card/list buttons);
  the service edits it via `edit_message_text`.
- Keyboard anchor is a separate message carrying `ReplyKeyboardMarkup`;
  a new anchor is sent on every tab flip and the previous anchor is deleted.
"""

from __future__ import annotations

from typing import Final

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
)
from aiogram.types import InlineKeyboardMarkup

from call_bot.repositories.redis_session import RedisTraineeSession
from libs.telegram.edit_message import edit_message
from libs.templates.main_keyboard import ActiveTab, main_reply_keyboard

logger = structlog.get_logger(__name__)

_ANCHOR_TEXT: Final[str] = "☰"

# Narrow "message already gone" exceptions — shared between delete_message
# call sites so we suppress the same set everywhere.
_MESSAGE_GONE_EXCEPTIONS: Final[tuple[type[Exception], ...]] = (
    TelegramBadRequest,
    TelegramNotFound,
    TelegramForbiddenError,
)


class MainMessageService:
    __slots__ = ("_bot", "_session")

    _bot: Bot
    _session: RedisTraineeSession

    def __init__(self, session: RedisTraineeSession, bot: Bot) -> None:
        self._session = session
        self._bot = bot

    async def _install_anchor(
        self, telegram_id: int, active_tab: ActiveTab
    ) -> None:
        """Send anchor carrying the new reply-keyboard; delete previous anchor."""
        new_anchor = await self._bot.send_message(
            chat_id=telegram_id,
            text=_ANCHOR_TEXT,
            reply_markup=main_reply_keyboard(active_tab),
        )
        prev_anchor = await self._session.get_keyboard_anchor_msg_id(telegram_id)
        # Save new id BEFORE deleting old — if delete fails we still track the
        # live anchor (prevents orphan accumulation if the save step ever races).
        await self._session.save_keyboard_anchor_msg_id(
            telegram_id, new_anchor.message_id
        )
        if prev_anchor is not None:
            try:
                await self._bot.delete_message(telegram_id, prev_anchor)
            except _MESSAGE_GONE_EXCEPTIONS as e:
                logger.debug(
                    "anchor_delete_suppressed",
                    telegram_id=telegram_id,
                    msg_id=prev_anchor,
                    error=str(e),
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
        """Edit the main message and, on tab flip, re-install the anchor.

        Reads `prev_tab` BEFORE the edit so that an edit failure does not
        leave Redis claiming a tab that is not visible to the user.
        """
        prev_tab = await self._session.get_active_tab(telegram_id)

        try:
            await edit_message(
                self._bot,
                chat_id=telegram_id,
                message_id=main_msg_id,
                text=content_text,
                reply_markup=content_kb,
            )
        except TelegramNetworkError:
            logger.warning(
                "main_render_network_error",
                telegram_id=telegram_id,
                main_msg_id=main_msg_id,
            )
            return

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
