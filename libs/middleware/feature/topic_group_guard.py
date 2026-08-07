"""Generic group-surface guard (design §3.12 / §7.2). A fusion of
ManagerAccessMiddleware (toast-on-deny + access log) and ContentFilterMiddleware
(delete junk + self-deleting hint) — but for a forum group, not DM/FSM. The
board is deliberately NOT a Telegram-closed topic (a closed topic can't exempt
the answering employee) — NEVER "improve" it to a closed topic.

Constructed by the feature with `is_allowed(chat_id, user_id)` + board topic id.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramServerError,
)
from aiogram.types import CallbackQuery, Message, TelegramObject

from libs.telegram.schedule_delete import schedule_delete
from libs.telegram.service_messages import (
    DELETABLE_SERVICE_TYPES,
    SERVICE_CONTENT_TYPES,
    spawn_service_delete,
)
from libs.templates.topic_group import TopicGroupTemplates

logger = structlog.get_logger(__name__)


def _chat_id(event: TelegramObject) -> int | None:
    """The chat id an update belongs to, or None when it carries no chat."""
    if isinstance(event, CallbackQuery):
        return event.message.chat.id if event.message else None
    if isinstance(event, Message):
        return event.chat.id
    return None


def _general_delete_hint(
    *, in_general: bool, cards_only: bool, allowed: bool
) -> str | None:
    """None means «not a General-policy deletion» — `_on_message` still runs the
    plain access gate afterward. Two reasons to delete are not the same reason:
    on a cards-only surface EVERY human line goes, member or not. On an open
    surface (the lab's rooms since T27) only a STRANGER's does — a member is
    talking to their colleagues, which is what a room is for, and the cards
    live above them."""
    if not (in_general and (cards_only or not allowed)):
        return None
    return (
        TopicGroupTemplates.no_writing_here()
        if allowed
        else TopicGroupTemplates.no_access()
    )


class TopicGroupGuard(BaseMiddleware):
    __slots__ = (
        "_board_topic_id",
        "_general_is_cards_only",
        "_group_id",
        "_is_allowed",
    )

    def __init__(
        self,
        is_allowed: Callable[[int, int], Awaitable[bool]],
        *,
        group_id: int,
        board_topic_id: int,
        general_is_cards_only: bool,
    ) -> None:
        """`general_is_cards_only` is REQUIRED, and deliberately has no default.

        It decides whether General is a noticeboard or a place people talk in,
        and the two surfaces disagree: the DOCTOR's groups stay cards-only, the
        LAB's rooms open (queue §12 — a room is a shared workplace). A default
        would quietly hand a future surface whichever answer happened to be
        written here, so every construction site says which it means.
        """
        self._is_allowed = is_allowed
        self._group_id = group_id
        self._board_topic_id = board_topic_id
        self._general_is_cards_only = general_is_cards_only
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        # This guard is an OUTER middleware, so it runs BEFORE the router's
        # LabGroupFilter. It must therefore only act on its OWN group — any other
        # chat (a DM, another group) is passed straight through so the filter (and
        # other routers) can decide, never denied with a wrong-surface toast.
        if _chat_id(event) != self._group_id:
            return await handler(event, data)
        if isinstance(event, CallbackQuery):
            return await self._on_button(handler, event, data)
        if isinstance(event, Message):
            return await self._on_message(handler, event, data)
        return await handler(event, data)

    async def _on_button(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        cb: CallbackQuery,
        data: dict[str, Any],
    ) -> Any:
        chat_id = cb.message.chat.id if cb.message else 0
        user_id = cb.from_user.id
        if await self._is_allowed(chat_id, user_id):
            return await handler(cb, data)
        await cb.answer(TopicGroupTemplates.no_access(), show_alert=False)
        logger.info(
            "group_access_denied", chat_id=chat_id, user_id=user_id, surface="group"
        )
        return None

    async def _on_message(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        msg: Message,
        data: dict[str, Any],
    ) -> Any:
        if msg.content_type in DELETABLE_SERVICE_TYPES:
            # F2-61: service plaques are junk in a working group — delete on
            # sight (bot-authored pin plaques included; this check runs BEFORE
            # the is_bot branch). The three groups grant can_delete_messages
            # (verified live 2026-07-24); a rights loss pages ONCE per chat.
            assert msg.bot is not None
            # `group_service_message_deleted` is logged by the delete task on
            # actual success (post-work 2026-07-25 — no claim before the fact).
            spawn_service_delete(
                msg.bot, msg.chat.id, msg.message_id, str(msg.content_type)
            )
            return None
        if (msg.from_user is not None and msg.from_user.is_bot) or (
            msg.content_type in SERVICE_CONTENT_TYPES
        ):
            # Bot-authored + UNDELETABLE service messages are silently IGNORED
            # (design §4.4): the creation plaques cannot be deleted, and a foreign
            # bot's file must never reach the paid intake (Bot API 10.0 lets bots
            # see certain bot messages).
            logger.info(
                "group_message_ignored",
                chat_id=msg.chat.id,
                content_type=msg.content_type,
                from_bot=bool(msg.from_user and msg.from_user.is_bot),
            )
            return None

        chat_id = msg.chat.id
        user_id = msg.from_user.id if msg.from_user else 0
        allowed = await self._is_allowed(chat_id, user_id)
        # fix-3 §4.19 (item t): the board/General thread holds BOT CARDS ONLY.
        # Every human message — text or media, operator or not — is deleted with
        # a self-deleting hint, so nothing a person writes can sit above the
        # cards. An operator is pointed at the girl's topic (where her words
        # reach the manager); an outsider gets the access line. The girl-less
        # general Q&A that used to live here is gone with its input.
        # (Personal-topic content is agent-classified elsewhere — not this
        # guard's job.)
        # F-2A-1: real General/board messages arrive with message_thread_id=None
        # (never 1), so `== self._board_topic_id (1)` alone never matched — also
        # accept None when the board lives in General.
        in_general = msg.message_thread_id == self._board_topic_id or (
            self._board_topic_id == 1 and msg.message_thread_id is None
        )
        general_hint = _general_delete_hint(
            in_general=in_general,
            cards_only=self._general_is_cards_only,
            allowed=allowed,
        )
        if general_hint is not None:
            await self._delete_with_hint(msg, general_hint)
            logger.info(
                "general_message_deleted",
                chat_id=chat_id,
                user_id=user_id,
                allowed=allowed,
                content_type=msg.content_type,
            )
            return None
        if not allowed:
            await self._delete_with_hint(msg, TopicGroupTemplates.no_access())
            logger.info(
                "group_text_deleted", chat_id=chat_id, user_id=user_id, allowed=False
            )
            return None
        return await handler(msg, data)

    async def _delete_with_hint(self, msg: Message, hint: str) -> None:
        """lab-one §4.7: the hint posts FIRST, then BOTH ids die together.

        The old order deleted the human's message instantly and answered into
        the gap, so the writer saw a hint with nothing to attach it to. Now the
        message lives its 3 seconds beside the answer and they go together —
        the DM content-filter pattern, the unified transient rule
        (`middleware.md` §11). The guard still returns before any handler, so a
        General file never reaches paid intake during those 3 seconds.
        """
        assert msg.bot is not None
        to_delete = [msg.message_id]
        try:
            reply = await msg.answer(hint)
            to_delete.append(reply.message_id)
        except (
            TelegramBadRequest,
            TelegramForbiddenError,
            TelegramNetworkError,
            TelegramServerError,
        ):
            # The hint is a courtesy; the DELETION is the guard's contract. A
            # failed answer (rights revoked, migration, transient network) must
            # not leave the junk standing forever (post-work, error-handling.md
            # §5 transient-complete set).
            logger.exception(
                "general_hint_post_failed",
                chat_id=msg.chat.id,
                user_id=msg.from_user.id if msg.from_user else 0,
            )
        schedule_delete(msg.bot, msg.chat.id, to_delete)
