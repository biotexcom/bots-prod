"""Anchor message + main message coordinator (Phase S5c).

Telegram constraint: a message can attach EITHER `InlineKeyboardMarkup` OR
`ReplyKeyboardMarkup`, never both. This service uses an `InlineKeyboardMarkup`
on a dedicated 'anchor' message above the main message, so the trainee can
flip tabs without sending a chat message.

`install_main` sends both anchor + main on /start, persists their ids,
and tracks them in the cleanup list for the next /start batch-delete.
`update_anchor_tab` swaps the inline-tab colours via `editMessageReplyMarkup`.
`render_main` edits the main message text and, on tab flip, also flips the
anchor colours.
"""

from __future__ import annotations

import contextlib
from typing import Final

import asyncpg
import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramNotFound,
)
from aiogram.types import InlineKeyboardMarkup

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from libs.core.i18n import _t
from libs.telegram.edit_message import edit_message
from libs.repositories.unseen_lab_messages import UnseenLabCounts
from libs.templates.main_keyboard import LOCKED_TABS, ActiveTab, build_tab_row

logger = structlog.get_logger(__name__)


def _anchor_text() -> str:
    return _t(
        ru="☰\n📞 Обзвон\n💎 Потенциальные анкеты\n❓ Помощник",
        uz="☰\n📞 Qo'ng'iroqlar\n💎 Potensial anketalar\n❓ Yordamchi",
    )


# Substring used by Telegram for "edit produced no change" — routine no-op.
_NOT_MODIFIED: Final[str] = "message is not modified"


def _tab_markup(
    active_tab: ActiveTab,
    blocked_tabs: frozenset[ActiveTab] = frozenset(),
    potential_badge: int = 0,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            build_tab_row(
                active_tab=active_tab,
                blocked_tabs=blocked_tabs,
                potential_badge=potential_badge,
            )
        ]
    )


class MainMessageService:
    __slots__ = ("_bot", "_session", "_unseen")

    def __init__(
        self,
        session: RedisTraineeSession,
        bot: Bot,
        unseen_reader: UnseenLabCounts | None = None,
    ) -> None:
        self._session = session
        self._bot = bot
        # 1d C7: the 💎 tab 💬 badge source — optional kwarg keeps the ~10
        # existing test constructions valid; the provider injects it.
        self._unseen = unseen_reader

    async def _potential_badge(self, telegram_id: int) -> int:
        if self._unseen is None:
            return 0
        try:
            return await self._unseen.girls_with_unseen(telegram_id)
        except (asyncpg.PostgresError, asyncpg.InterfaceError):
            # The badge is decoration — a DB blip must never break the anchor.
            logger.warning("unseen_badge_failed", telegram_id=telegram_id)
            return 0

    async def install_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab = "obzvon",
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
    ) -> tuple[int, int]:
        """Send anchor + main, persist ids, track for /start cleanup.

        Returns ``(anchor_msg_id, main_msg_id)``.
        """
        anchor = await self._bot.send_message(
            chat_id=telegram_id,
            text=_anchor_text(),
            reply_markup=_tab_markup(
                active_tab, potential_badge=await self._potential_badge(telegram_id)
            ),
        )
        try:
            await self._bot.pin_chat_message(
                chat_id=telegram_id,
                message_id=anchor.message_id,
                disable_notification=False,
            )
        except (TelegramBadRequest, TelegramNotFound):
            logger.debug("anchor_pin_failed", telegram_id=telegram_id)
        await self._session.save_anchor_msg_id(telegram_id, anchor.message_id)
        await self._session.track_cleanup_msg_id(telegram_id, anchor.message_id)

        main = await self._bot.send_message(
            chat_id=telegram_id,
            text=content_text,
            reply_markup=content_kb,
        )
        await self._session.save_main_msg_id(telegram_id, main.message_id)
        await self._session.track_cleanup_msg_id(telegram_id, main.message_id)
        await self._session.save_active_tab(telegram_id, active_tab)
        logger.info(
            "main_installed",
            telegram_id=telegram_id,
            anchor_msg_id=anchor.message_id,
            main_msg_id=main.message_id,
            active_tab=active_tab,
        )
        return anchor.message_id, main.message_id

    async def update_anchor_tab(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab,
        blocked_tabs: frozenset[ActiveTab] = frozenset(),
    ) -> None:
        """Swap colours on the anchor inline-tab row (text unchanged).

        TelegramForbiddenError is NOT caught here — bot-blocked must surface so
        TelegramErrorMiddleware logs it to the telegram error topic. Swallowing
        it would leave the trainee marked active forever after they block.
        """
        anchor_id = await self._session.get_anchor_msg_id(telegram_id)
        if anchor_id is None:
            logger.warning(
                "anchor_missing_skip_update",
                telegram_id=telegram_id,
            )
            return
        try:
            await self._bot.edit_message_reply_markup(
                chat_id=telegram_id,
                message_id=anchor_id,
                reply_markup=_tab_markup(
                    active_tab,
                    blocked_tabs,
                    potential_badge=await self._potential_badge(telegram_id),
                ),
            )
        except TelegramBadRequest as e:
            if _NOT_MODIFIED in str(e):
                logger.debug(
                    "anchor_not_modified",
                    telegram_id=telegram_id,
                    anchor_id=anchor_id,
                )
                # idempotent re-tap — anchor IS already in the requested colour
                await self._session.save_active_tab(telegram_id, active_tab)
                return
            logger.warning(
                "anchor_update_bad_request",
                telegram_id=telegram_id,
                anchor_id=anchor_id,
                error=str(e),
            )
            return
        except TelegramNotFound as e:
            logger.warning(
                "anchor_update_not_found",
                telegram_id=telegram_id,
                anchor_id=anchor_id,
                error=str(e),
            )
            return
        # TelegramForbiddenError NOT caught — bot-blocked surfaces upstream.
        await self._session.save_active_tab(telegram_id, active_tab)

    async def render_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab,
        main_msg_id: int,
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
        blocked_tabs: frozenset[ActiveTab] = frozenset(),
    ) -> None:
        """Edit the main message and, on tab flip, also flip anchor colours.

        Reads `prev_tab` BEFORE the edit so an edit failure doesn't leave
        Redis claiming a tab the user can't see.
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
        # Tab flipped — also update the anchor (and persist active_tab inside).
        await self.update_anchor_tab(
            telegram_id, active_tab=active_tab, blocked_tabs=blocked_tabs
        )
        logger.info(
            "active_tab_flipped",
            telegram_id=telegram_id,
            from_tab=prev_tab,
            to_tab=active_tab,
        )

    async def repost_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab,
        old_main_msg_id: int,
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
    ) -> int:
        """Delete the old main message, send a fresh one at the bottom (Bug #1).

        Used when re-entering Потенциальные: the list is re-posted as a NEW
        bottom message so it never sinks under leftover clutter. The anchor is
        NOT re-pinned (no new "X закрепил(а)" service line); only the tab colours
        flip on the existing anchor. The new id is persisted + tracked for the
        next /start cleanup. Returns the new main message id.
        """
        with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
            await self._bot.delete_message(
                chat_id=telegram_id, message_id=old_main_msg_id
            )
        sent = await self._bot.send_message(
            chat_id=telegram_id,
            text=content_text,
            reply_markup=content_kb,
            parse_mode="HTML",
        )
        await self._session.save_main_msg_id(telegram_id, sent.message_id)
        await self._session.track_cleanup_msg_id(telegram_id, sent.message_id)
        await self.update_anchor_tab(telegram_id, active_tab=active_tab)
        logger.info(
            "main_reposted",
            telegram_id=telegram_id,
            old_main_msg_id=old_main_msg_id,
            new_main_msg_id=sent.message_id,
            active_tab=active_tab,
        )
        return sent.message_id

    async def set_anchor_block(
        self,
        telegram_id: int,
        *,
        blocked_tabs: frozenset[ActiveTab] = frozenset(),
    ) -> None:
        active = await self._session.get_active_tab(telegram_id)
        if active is None:
            logger.warning(
                "set_anchor_block_no_active_tab",
                telegram_id=telegram_id,
            )
            return
        await self.update_anchor_tab(
            telegram_id,
            active_tab=active,
            blocked_tabs=blocked_tabs,
        )

    async def obzvon_blocked_tabs(self, telegram_id: int) -> frozenset[ActiveTab]:
        """Single source of truth for the Обзвон red-block predicate: the 💎/❓
        tabs are red (LOCKED_TABS) while a contact card is open OR the add-contact
        flow is in progress, blue (empty) otherwise. Used by both the anchor sync
        and the tab-switch coordinator so the rule has one definition.
        """
        current = await self._session.get_current_contact_id(telegram_id)
        adding = await self._session.get_adding_contact(telegram_id)
        return LOCKED_TABS if (current is not None or adding) else frozenset()

    async def sync_obzvon_anchor(self, telegram_id: int) -> None:
        """Bug #1: the 💎/❓ tabs stay red the whole time the Обзвон surface is
        locked (a contact card is open OR the add-contact flow is in progress)
        and flip to blue only when the trainee returns to the list.

        Off the Обзвон tab this is a no-op (blocked-tab colours apply only to
        that surface).
        """
        if await self._session.get_active_tab(telegram_id) != "obzvon":
            return
        blocked = await self.obzvon_blocked_tabs(telegram_id)
        await self.set_anchor_block(telegram_id, blocked_tabs=blocked)
