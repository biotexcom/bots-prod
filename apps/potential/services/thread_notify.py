"""ThreadNotifier — put an incoming message on the manager's screen.

Change 17 (owner 2026-07-29). fix-2 built the whole correspondence thread — the
renderer, the [Ответить]/[Прочитано] buttons, the temp file links, the 💬N badge,
the fold — and shipped it UNREACHABLE: `post_thread_fresh` had no production
caller. The lab's answer was written to the event store, the badge counted it, and
the manager never saw a word of it; the inbox flow it replaced had already been
deleted (T18). The doctor's words still arrived only because the old relay DM
survived.

This service is the missing caller. It lives on the POTENTIAL side, beside the
thread it posts, and the sinks that write incoming messages (`lab_sink`,
`doctor_sink`) fire it as supervised fire-and-forget — the `DoctorDispatchService`
precedent, APP-scoped and pool-built.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import asyncpg
import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramServerError,
)

from apps.potential.features.potential_pipeline.handlers.track_b.thread import (
    conversation_key,
    post_thread_fresh,
    schedule_thread_repost,
)
from apps.potential.repositories.candidate_events_repo import (
    CandidateEventsRepository,
)

if TYPE_CHECKING:
    from aiogram import Bot

    from apps.potential.repositories.redis_potential_session import (
        RedisPotentialSession,
    )
    from apps.potential.services.track_state.conversation_state import (
        ConversationPerformer,
    )
    from libs.files.link_tokens import LinkTokenService

logger = structlog.get_logger(__name__)


class ThreadNotifier:
    """Re-draw one performer's thread under the girl's card, for her manager."""

    __slots__ = ("_bot", "_domain", "_events", "_links", "_pool", "_session")

    def __init__(
        self,
        pool: asyncpg.Pool,
        *,
        bot: Bot,
        session: RedisPotentialSession,
        links: LinkTokenService,
        domain: str,
    ) -> None:
        self._pool = pool
        self._bot = bot
        self._session = session
        self._links = links
        self._domain = domain
        self._events = CandidateEventsRepository(pool)

    async def _manager_of(self, contact_id: int) -> int | None:
        row: int | None = await self._pool.fetchval(
            "SELECT assigned_to FROM call_bot.contacts WHERE id = $1", contact_id
        )
        return row

    async def notify(
        self, *, contact_id: int, performer: ConversationPerformer
    ) -> None:
        """Post (or re-post) this performer's round to the girl's manager.

        Silent when she has no manager or the round is empty — a message with
        nowhere to land must never raise inside a sink's fire-and-forget.
        """
        manager_id = await self._manager_of(contact_id)
        if manager_id is None:
            logger.warning(
                "thread_notify_no_manager",
                contact_id=contact_id,
                performer=performer.value,
            )
            return
        events = await self._events.get_for_contact(contact_id)
        await post_thread_fresh(
            self._bot,
            self._session,
            self._links,
            telegram_id=int(manager_id),
            contact_id=contact_id,
            events=events,
            performer=performer,
            domain=self._domain,
        )

    async def close_thread(
        self, *, contact_id: int, performer: ConversationPerformer
    ) -> None:
        """lab-one §4.3: the channel behind this thread is gone — strip the
        on-screen thread message's keyboard and kill its link tokens, so
        [Ответить] cannot post into a room that no longer exists.

        The thread MESSAGE and the girl's history stay: only the affordance
        dies. Silent when she has no manager or nothing is on screen; a
        Telegram failure degrades (the transient-complete set) because this
        runs inside a sink whose caller must never break the lab UI.
        """
        manager_id = await self._manager_of(contact_id)
        if manager_id is None:
            return
        tid = int(manager_id)
        await self._links.kill_conversation(
            conversation_key(tid, contact_id, performer.value)
        )
        msg_id = await self._session.get_thread_msg_id(tid, contact_id, performer.value)
        if msg_id is None:
            return
        try:
            await self._bot.edit_message_reply_markup(
                chat_id=tid, message_id=msg_id, reply_markup=None
            )
        except (
            TelegramBadRequest,
            TelegramForbiddenError,
            TelegramNetworkError,
            TelegramServerError,
        ) as exc:
            # Degrade, never fail: the topic is already deleted and the girl's
            # history is intact — a stale keyboard is cosmetic.
            logger.warning(
                "thread_close_markup_failed",
                contact_id=contact_id,
                performer=performer.value,
                error=str(exc),
            )


_NOTIFY_TASKS: set[asyncio.Task[None]] = set()


def fire_thread_notify(
    notifier: ThreadNotifier | None,
    *,
    contact_id: int,
    performer: ConversationPerformer,
) -> None:
    """Supervised fire-and-forget, debounced — the `fire_forward` shape.

    The sink never waits on Telegram I/O, and a burst of replies inside
    `THREAD_REPOST_DEBOUNCE_S` collapses into ONE repost. `None` (a sink built
    without the notifier, as every unit test does) is a no-op.
    """
    if notifier is None:
        return

    async def _run() -> None:
        task = asyncio.create_task(
            notifier.notify(contact_id=contact_id, performer=performer)
        )
        _NOTIFY_TASKS.add(task)
        task.add_done_callback(_NOTIFY_TASKS.discard)
        task.add_done_callback(_log_notify_task)
        await task

    schedule_thread_repost(
        _run,
        telegram_id=0,  # the manager is resolved inside; the key is per-girl
        contact_id=contact_id,
        performer=performer.value,
    )


def _log_notify_task(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    if (exc := task.exception()) is not None:
        logger.error("thread_notify_failed", error=str(exc), exc_info=exc)
