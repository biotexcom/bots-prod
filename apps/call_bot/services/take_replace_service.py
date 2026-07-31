"""Take-and-replace — the previous holder loses the girl, silently.

When a manager adopts a card that sat in somebody's call list, that somebody is
told NOTHING (LOCKED §3): no toast, no message. His list simply loses her and
gains one fresh card through the ordinary batch machinery (LOCKED §4). A batch
with nothing left to deal leaves the list one shorter — never an error, and
never a failure toward the manager who is adopting.

Everything here runs AFTER the adopt transaction has committed, so no failure
may undo it; failures are logged to the error topic instead (design §18) and
the holder's screen self-heals on his next tap.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import structlog

from apps.call_bot.features.trainee.render_batch import fire_and_forget_batch_render
from libs.core.constants import BATCH_SIZE
from libs.core.i18n import _lang_var
from libs.repositories.batch_cleanup import remove_contact_from_all_batches

if TYPE_CHECKING:
    from aiogram import Bot
    from redis.asyncio import Redis

    from apps.call_bot.repositories.protocols import ContactBatchReader
    from apps.call_bot.repositories.redis_call_state import RedisCallState
    from apps.call_bot.repositories.redis_session import RedisTraineeSession
    from libs.core.config import Settings

logger = structlog.get_logger(__name__)


class TakeReplaceService:
    """Strip a taken girl from the previous holder's list and top it back up."""

    __slots__ = ("_batch", "_bot", "_call_state", "_redis", "_session", "_settings")

    def __init__(
        self,
        *,
        session: RedisTraineeSession,
        redis: Redis,
        batch: ContactBatchReader,
        call_state: RedisCallState,
        bot: Bot,
        settings: Settings,
    ) -> None:
        self._session = session
        self._redis = redis
        self._batch = batch
        self._call_state = call_state
        self._bot = bot
        self._settings = settings

    async def run(self, previous_holder: int, contact_id: int) -> None:
        """Strip, top up, repaint — the whole silent hand-over."""
        logger.info(
            "take_replace_started", manager_id=previous_holder, contact_id=contact_id
        )
        await self.strip_now(previous_holder, contact_id)
        replaced = await self._top_up(previous_holder)
        await self._repaint(previous_holder)
        logger.info(
            "take_replace_completed",
            manager_id=previous_holder,
            contact_id=contact_id,
            replaced=replaced,
            exhausted=int(replaced == 0),
        )

    async def strip_now(self, holder: int, contact_id: int) -> None:
        """The SYNCHRONOUS half — she leaves every batch that still holds her.

        A self-adopt awaits this before the adopting manager's own list is
        re-rendered, so his repaint cannot race the strip and show her twice.
        """
        await remove_contact_from_all_batches(self._redis, contact_id)
        if await self._session.get_current_contact_id(holder) == contact_id:
            # Otherwise his session keeps pointing at a card that is no longer
            # his and behaviour capture stamps her id onto all his events.
            await self._session.save_current_contact_id(holder, None)

    async def _top_up(self, holder: int) -> int:
        """Deal ONE replacement card when his list has room. Returns how many."""
        batch = await self._session.get_batch(holder)
        if batch is None or len(batch) >= BATCH_SIZE:
            return 0
        cursor = await self._session.get_last_contact_id(holder) or 0
        picked = await self._batch.assign_batch(holder, 1, cursor)
        if not picked and cursor:
            # Wrap to the head of the queue — the resume_batch pattern.
            picked = await self._batch.assign_batch(holder, 1, 0)
        if not picked:
            return 0
        contact = picked[0]
        await self._session.save_batch(holder, [*batch, contact.id], contact.id)
        return 1

    async def _repaint(self, holder: int) -> None:
        """Repaint his list — ONLY when he is resting on it.

        Repainting mid-flow would destroy the screen he is actually looking at:
        a card he opened, or the «введите номер» prompt of his own add flow. In
        those cases the Redis fix alone is correct and his next tap repaints.
        """
        if await self._session.get_active_tab(holder) != "obzvon":
            return
        if await self._session.get_adding_contact(holder):
            return
        if await self._session.get_current_contact_id(holder) is not None:
            return
        msg_id = await self._session.get_main_msg_id(holder)
        batch = await self._session.get_batch(holder)
        if msg_id is None or batch is None:
            return
        states = await self._call_state.get_batch_states(holder, batch)
        fresh_ad = await self._session.get_batch_ad_fresh(holder)
        # HIS language, not the adopting manager's: _lang_var is a ContextVar
        # and this coroutine inherits the adopter's request context
        # (webhook_card_renderer.py's precedent for rendering for somebody else).
        _lang_var.set(await self._session.get_lang(holder))
        fire_and_forget_batch_render(
            self._bot,
            holder,
            batch,
            states,
            msg_id,
            webapp_url=self._settings.call.webapp_url,
            fresh_ad_ids=frozenset(fresh_ad),
        )


_pending: set[asyncio.Task[None]] = set()


def _on_done(task: asyncio.Task[None]) -> None:
    _pending.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error("take_replace_failed", exc_info=task.exception())


def fire_and_forget_take_replace(
    service: TakeReplaceService, previous_holder: int, contact_id: int
) -> None:
    """Run the hand-over in the background — the adopter never waits for it."""
    task = asyncio.create_task(
        service.run(previous_holder, contact_id),
        name=f"take-replace-{previous_holder}-{contact_id}",
    )
    _pending.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_take_replace() -> None:
    """Await all pending hand-over tasks. For tests + E2E teardown."""
    if _pending:
        await asyncio.gather(*_pending, return_exceptions=True)
