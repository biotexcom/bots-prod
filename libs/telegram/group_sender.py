"""GroupSender — the ONE flood-aware gateway for forum-group sends/edits
(Конвейер-1-fix-1 design §4.1, Change A).

Telegram gives every group ONE ~20-actions/minute budget SHARED by sends and
edits (TDLib maintainer, tdlib/td#3034). This class is the single choke point:
a per-chat FIFO queue drained by one worker task per chat, paced at
MAX_ACTIONS_PER_MINUTE, with ≥ SAME_MESSAGE_EDIT_SPACING_S between edits of the
same message. `TelegramRetryAfter` pauses the WHOLE per-chat queue and retries
the item transparently (the caller never sees the 429 — the PTB "global brake"
model); a large retry_after additionally halves the drain rate for a minute.
No-op edits are suppressed locally; a newer queued edit for the same message
DROPS the older waiting one (coalescing) — per-message order is preserved
(Telegram imposes no cross-message edit ordering). BadRequest / NotFound /
Forbidden re-raise into the awaiting caller: business handling stays at the
call site.

The Конвейер-2 doctor group is the second consumer (rule-of-two → libs).
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Any, Literal, cast

import structlog
from aiogram.exceptions import TelegramRetryAfter

if TYPE_CHECKING:
    from collections.abc import Sequence

    from aiogram import Bot
    from aiogram.types import (
        ForumTopic,
        InlineKeyboardMarkup,
        InputFile,
        InputRichMessage,
        MediaUnion,
        Message,
        ReactionTypeUnion,
        ReplyParameters,
    )

logger = structlog.get_logger(__name__)

# 20 msgs/min per group, sends+edits SHARED (tdlib/td#3034) — 18 leaves headroom.
MAX_ACTIONS_PER_MINUTE = 18
PACING_WINDOW_S = 60.0
# Heuristic same-message edit spacing — no documented per-message number exists.
SAME_MESSAGE_EDIT_SPACING_S = 1.1
# retry_after at/above this halves the drain rate for HALVED_DRAIN_WINDOW_S.
LARGE_RETRY_AFTER_S = 10
HALVED_DRAIN_WINDOW_S = 60.0
QUEUE_DEPTH_WARN = 20
DRAIN_TIMEOUT_S = 5.0
# H3: per-message dedup state (_last_content/_last_edit_at) is unbounded without
# this cap — a long-lived process editing thousands of distinct messages would
# leak. Evict oldest-insert once over the cap; the eviction consequence is benign
# by design (one redundant no-op slot / one missed 1.1 s spacing on a message not
# touched in ≥512 later edits).
DEDUP_CACHE_MAX = 512

type EditKey = tuple[int, int]  # (chat_id, message_id)
type ActionKind = Literal["send", "edit", "topic", "pin"]  # logging + pacing label


@dataclass(slots=True)
class _Action:
    run: Callable[[], Awaitable[Any]]
    future: asyncio.Future[Any]
    kind: ActionKind
    edit_key: EditKey | None = None  # set → coalescible (edits only)
    content_hash: str | None = None  # set → no-op-suppressible
    superseded: bool = False


class GroupSender:
    __slots__ = (
        "_bot",
        "_clock",
        "_halved_until",
        "_last_content",
        "_last_edit_at",
        "_queues",
        "_sent_at",
        "_sleeper",
        "_stopping",
        "_wakeups",
        "_workers",
    )

    def __init__(
        self,
        bot: Bot,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._bot = bot
        self._clock = clock
        self._sleeper = sleeper
        self._queues: dict[int, deque[_Action]] = {}
        self._wakeups: dict[int, asyncio.Event] = {}
        self._workers: dict[int, asyncio.Task[None]] = {}
        self._sent_at: dict[int, deque[float]] = {}
        self._halved_until: dict[int, float] = {}
        self._last_edit_at: dict[EditKey, float] = {}
        self._last_content: dict[EditKey, str] = {}
        self._stopping = False

    # ------------------------------------------------------------------ #
    # Public API — mirrors the aiogram calls the lab uses today.          #
    # ------------------------------------------------------------------ #
    @staticmethod
    def _general_to_none(message_thread_id: int | None) -> int | None:
        # Telegram's General topic has NO addressable thread id — a send must
        # OMIT message_thread_id (pass None). `message_thread_id=1` is a myth the
        # real Bot API rejects («message thread not found»); see the
        # telegram-features skill (forum-topics.md). The lab uses the sentinel
        # GENERAL_THREAD_ID=1 internally, so translate it to None here at the one
        # send boundary — every General send goes out wire-correct (F-2A-1).
        # An already-None thread passes straight through: it is the SAME wire
        # shape the sentinel resolves to, so accepting it costs no guarantee.
        return None if message_thread_id == 1 else message_thread_id

    async def send_message(
        self,
        chat_id: int,
        *,
        message_thread_id: int,
        text: str,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
        reply_parameters: ReplyParameters | None = None,
    ) -> Message:
        return await self._submit(
            chat_id,
            kind="send",
            run=lambda: self._bot.send_message(
                chat_id=chat_id,
                message_thread_id=self._general_to_none(message_thread_id),
                text=text,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
                reply_parameters=reply_parameters,
            ),
        )

    async def send_photo(
        self,
        chat_id: int,
        photo: InputFile | str,
        *,
        message_thread_id: int | None,
        caption: str | None = None,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
        reply_parameters: ReplyParameters | None = None,
    ) -> Message:
        return await self._submit(
            chat_id,
            kind="send",
            run=lambda: self._bot.send_photo(
                chat_id=chat_id,
                photo=photo,
                message_thread_id=self._general_to_none(message_thread_id),
                caption=caption,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
                reply_parameters=reply_parameters,
            ),
        )

    async def send_document(
        self,
        chat_id: int,
        document: InputFile | str,
        *,
        message_thread_id: int | None,
        caption: str | None = None,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
        reply_parameters: ReplyParameters | None = None,
    ) -> Message:
        return await self._submit(
            chat_id,
            kind="send",
            run=lambda: self._bot.send_document(
                chat_id=chat_id,
                document=document,
                message_thread_id=self._general_to_none(message_thread_id),
                caption=caption,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
                reply_parameters=reply_parameters,
            ),
        )

    async def send_video(
        self,
        chat_id: int,
        video: InputFile | str,
        *,
        message_thread_id: int | None,
        caption: str | None = None,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
        reply_parameters: ReplyParameters | None = None,
    ) -> Message:
        return await self._submit(
            chat_id,
            kind="send",
            run=lambda: self._bot.send_video(
                chat_id=chat_id,
                video=video,
                message_thread_id=self._general_to_none(message_thread_id),
                caption=caption,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
                reply_parameters=reply_parameters,
            ),
        )

    async def send_rich_message(
        self,
        chat_id: int,
        rich_message: InputRichMessage,
        *,
        message_thread_id: int | None,
        reply_markup: InlineKeyboardMarkup | None = None,
        reply_parameters: ReplyParameters | None = None,
    ) -> Message:
        """Bot API 10.2's block-tree message, through the paced gateway.

        Norm 10 (`test_no_direct_group_io`): a lab group send NEVER reaches for
        the raw `bot`, so the rich card gets its method here rather than a
        bypass. No `parse_mode` — the method has none; formatting is the blocks."""
        return await self._submit(
            chat_id,
            kind="send",
            run=lambda: self._bot.send_rich_message(
                chat_id=chat_id,
                rich_message=rich_message,
                message_thread_id=self._general_to_none(message_thread_id),
                reply_markup=reply_markup,
                reply_parameters=reply_parameters,
            ),
        )

    async def send_media_group(
        self,
        chat_id: int,
        media: Sequence[MediaUnion],
        *,
        message_thread_id: int,
        reply_parameters: ReplyParameters | None = None,
    ) -> list[Message]:
        """Post an album (2–10 items) as one paced group send. Telegram album
        homogeneity: photos+videos may share one album, documents must be a
        document-only album (the caller partitions). The album caption rides the
        LAST item (F2-55 — it renders under the whole pack); the General
        sentinel (1) translates to None. An album can carry NO keyboard (a Bot
        API fact — F2-53 posts the button as its own next message)."""
        return await self._submit(
            chat_id,
            kind="send",
            run=lambda: self._bot.send_media_group(
                chat_id=chat_id,
                media=list(media),
                message_thread_id=self._general_to_none(message_thread_id),
                reply_parameters=reply_parameters,
            ),
        )

    async def set_message_reaction(
        self, chat_id: int, message_id: int, reaction: Sequence[ReactionTypeUnion]
    ) -> None:
        """Set (or, with an EMPTY sequence, clear) a message's reactions — T36.

        Paced like every other group write: a reaction burst in a busy room draws
        on the same 20/min budget as its messages, and the mirror sets one per
        mirrored reaction. `kind="edit"` because that is what it is to Telegram's
        budget — a change to an existing message, not a new one."""
        await self._submit(
            chat_id,
            kind="edit",
            run=lambda: self._bot.set_message_reaction(
                chat_id=chat_id, message_id=message_id, reaction=list(reaction)
            ),
        )

    async def edit_message_text(
        self,
        chat_id: int,
        message_id: int,
        text: str | None = None,
        *,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
        rich_message: InputRichMessage | None = None,
    ) -> None:
        """Repaint a message's text — or, on Bot API 10.2, its BLOCK TREE.

        Exactly one of `text` / `rich_message` is meaningful; the rich arm is
        what repaints the lab checklist card (queue №10). The no-op dedup hashes
        whichever one arrived, so a rich repaint coalesces like any other edit."""
        key = (chat_id, message_id)
        # exclude_unset: an aiogram tree carries `Default` sentinels in fields
        # nobody set (e.g. `InputMediaPhoto.parse_mode` inside a photo block),
        # and pydantic cannot serialize the sentinel — a photo-carrying card
        # crashed EVERY repaint on the live stand (fix 6, owner's run
        # 2026-08-07). Unset fields carry no content worth hashing anyway.
        body = (
            text
            if rich_message is None
            else rich_message.model_dump_json(exclude_unset=True)
        )
        await self._submit(
            chat_id,
            kind="edit",
            edit_key=key,
            content_hash=_content_hash("text", body or "", reply_markup),
            run=lambda: self._bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=text,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
                rich_message=rich_message,
            ),
        )

    async def edit_message_caption(
        self,
        chat_id: int,
        message_id: int,
        caption: str,
        *,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> None:
        key = (chat_id, message_id)
        await self._submit(
            chat_id,
            kind="edit",
            edit_key=key,
            content_hash=_content_hash("caption", caption, reply_markup),
            run=lambda: self._bot.edit_message_caption(
                chat_id=chat_id,
                message_id=message_id,
                caption=caption,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
            ),
        )

    async def edit_message_reply_markup(
        self,
        chat_id: int,
        message_id: int,
        reply_markup: InlineKeyboardMarkup | None,
    ) -> None:
        key = (chat_id, message_id)
        await self._submit(
            chat_id,
            kind="edit",
            edit_key=key,
            content_hash=_content_hash("markup", "", reply_markup),
            run=lambda: self._bot.edit_message_reply_markup(
                chat_id=chat_id,
                message_id=message_id,
                reply_markup=reply_markup,
            ),
        )

    async def pin_chat_message(
        self, chat_id: int, message_id: int, *, disable_notification: bool = True
    ) -> None:
        await self._submit(
            chat_id,
            kind="pin",
            run=lambda: self._bot.pin_chat_message(
                chat_id=chat_id,
                message_id=message_id,
                disable_notification=disable_notification,
            ),
        )

    async def create_forum_topic(
        self,
        chat_id: int,
        name: str,
        *,
        icon_color: int | None = None,
        icon_custom_emoji_id: str | None = None,
    ) -> ForumTopic:
        return await self._submit(
            chat_id,
            kind="topic",
            run=lambda: self._bot.create_forum_topic(
                chat_id=chat_id,
                name=name,
                icon_color=icon_color,
                icon_custom_emoji_id=icon_custom_emoji_id,
            ),
        )

    async def edit_forum_topic(
        self,
        chat_id: int,
        message_thread_id: int,
        *,
        name: str | None = None,
        icon_custom_emoji_id: str | None = None,
    ) -> None:
        # kwargs pass through UNCHANGED — an omitted icon_custom_emoji_id must
        # stay omitted (None = keep the icon; "" would strip it).
        await self._submit(
            chat_id,
            kind="topic",
            run=lambda: self._bot.edit_forum_topic(
                chat_id=chat_id,
                message_thread_id=message_thread_id,
                name=name,
                icon_custom_emoji_id=icon_custom_emoji_id,
            ),
        )

    async def delete_forum_topic(self, chat_id: int, message_thread_id: int) -> None:
        await self._submit(
            chat_id,
            kind="topic",
            run=lambda: self._bot.delete_forum_topic(
                chat_id=chat_id,
                message_thread_id=message_thread_id,
            ),
        )

    async def hide_general_forum_topic(self, chat_id: int) -> None:
        await self._submit(
            chat_id,
            kind="topic",
            run=lambda: self._bot.hide_general_forum_topic(chat_id=chat_id),
        )

    async def edit_general_forum_topic(self, chat_id: int, name: str) -> None:
        # item 13: rename the built-in General topic to the board name («Анализы»).
        await self._submit(
            chat_id,
            kind="topic",
            run=lambda: self._bot.edit_general_forum_topic(chat_id=chat_id, name=name),
        )

    async def stop(self) -> None:
        """Drain up to DRAIN_TIMEOUT_S, then cancel workers + leftover futures."""
        self._stopping = True
        for wake in self._wakeups.values():
            wake.set()
        workers = [t for t in self._workers.values() if not t.done()]
        if workers:
            try:
                async with asyncio.timeout(DRAIN_TIMEOUT_S):
                    await asyncio.gather(*workers, return_exceptions=True)
            except TimeoutError:
                for t in workers:
                    t.cancel()
        pending = sum(len(q) for q in self._queues.values())
        for queue in self._queues.values():
            while queue:
                action = queue.popleft()
                if not action.future.done():
                    action.future.cancel()
        logger.info("group_sender_stopped", pending=pending)

    # ------------------------------------------------------------------ #
    # Internals.                                                          #
    # ------------------------------------------------------------------ #
    async def _submit[T](
        self,
        chat_id: int,
        *,
        kind: ActionKind,
        run: Callable[[], Awaitable[T]],
        edit_key: EditKey | None = None,
        content_hash: str | None = None,
    ) -> T:
        loop = asyncio.get_running_loop()
        action = _Action(
            run=run,
            future=loop.create_future(),
            kind=kind,
            edit_key=edit_key,
            content_hash=content_hash,
        )
        queue = self._queues.setdefault(chat_id, deque())
        wake = self._wakeups.setdefault(chat_id, asyncio.Event())
        if edit_key is not None:
            for waiting in queue:
                if waiting.edit_key == edit_key and not waiting.superseded:
                    waiting.superseded = True
                    if not waiting.future.done():
                        waiting.future.set_result(None)
                    logger.debug(
                        "group_send_dropped_coalesced",
                        chat_id=chat_id,
                        message_id=edit_key[1],
                    )
        queue.append(action)
        if len(queue) > QUEUE_DEPTH_WARN:
            logger.warning(
                "group_send_queue_depth_high", chat_id=chat_id, depth=len(queue)
            )
        wake.set()
        if chat_id not in self._workers or self._workers[chat_id].done():
            task = asyncio.create_task(
                self._worker(chat_id), name=f"group-sender-{chat_id}"
            )
            self._workers[chat_id] = task
            # A worker only exits on stop() (clean) or cancellation; any OTHER exit
            # is an unexpected crash whose traceback would otherwise be lost with the
            # un-awaited task. Surface it at ERROR (→ error topic); the next _submit
            # recreates the worker (the `.done()` check above).
            task.add_done_callback(partial(self._on_worker_done, chat_id))
        return cast(T, await action.future)

    def _on_worker_done(self, chat_id: int, task: asyncio.Task[None]) -> None:
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            logger.error("group_sender_worker_died", chat_id=chat_id, exc_info=exc)

    async def _worker(self, chat_id: int) -> None:
        queue = self._queues[chat_id]
        wake = self._wakeups[chat_id]
        while True:
            while not queue:
                if self._stopping:
                    return
                wake.clear()
                await wake.wait()
            action = queue.popleft()
            if action.superseded:
                continue  # its future was already resolved at supersede time
            await self._execute(chat_id, action)
            if self._stopping and not queue:
                return

    async def _execute(self, chat_id: int, action: _Action) -> None:  # noqa: C901
        if (
            action.edit_key is not None
            and action.content_hash is not None
            and self._last_content.get(action.edit_key) == action.content_hash
        ):
            # a no-op edit still burns a budget slot AND raises
            # «message is not modified» server-side — drop it locally
            logger.debug(
                "group_send_dropped_noop",
                chat_id=chat_id,
                message_id=action.edit_key[1],
            )
            if not action.future.done():
                action.future.set_result(None)
            return
        await self._pace(chat_id, action)
        while True:
            try:
                result = await action.run()
            except TelegramRetryAfter as exc:
                logger.warning(
                    "group_send_retry_after",
                    chat_id=chat_id,
                    retry_after=exc.retry_after,
                    kind=action.kind,
                )
                if exc.retry_after >= LARGE_RETRY_AFTER_S:
                    # the server said «slow down», not just «wait» — halve the
                    # drain rate for the next minute
                    self._halved_until[chat_id] = (
                        self._clock() + exc.retry_after + HALVED_DRAIN_WINDOW_S
                    )
                await self._sleeper(exc.retry_after)
                continue  # retry the SAME item; queue stays paused behind it
            except asyncio.CancelledError:
                if not action.future.done():
                    action.future.cancel()
                raise
            except Exception as exc:  # BadRequest/NotFound/Forbidden/bugs
                if not action.future.done():
                    action.future.set_exception(exc)
                # a rejected request still consumed a budget slot server-side
                self._record_sent(chat_id, action)
                return
            if not action.future.done():
                action.future.set_result(result)
            if action.edit_key is not None and action.content_hash is not None:
                self._last_content[action.edit_key] = action.content_hash
                _cap_oldest(self._last_content)  # H3: bound dedup state
            self._record_sent(chat_id, action)
            return

    def _effective_limit(self, chat_id: int) -> int:
        if self._clock() < self._halved_until.get(chat_id, 0.0):
            return MAX_ACTIONS_PER_MINUTE // 2
        return MAX_ACTIONS_PER_MINUTE

    async def _pace(self, chat_id: int, action: _Action) -> None:
        sent = self._sent_at.setdefault(chat_id, deque())
        while True:
            now = self._clock()
            while sent and now - sent[0] > PACING_WINDOW_S:
                sent.popleft()
            wait = 0.0
            if len(sent) >= self._effective_limit(chat_id):
                wait = sent[0] + PACING_WINDOW_S - now
            if action.edit_key is not None:
                last = self._last_edit_at.get(action.edit_key)
                if last is not None:
                    spacing = last + SAME_MESSAGE_EDIT_SPACING_S - now
                    wait = max(wait, spacing)
            if wait <= 0:
                return
            await self._sleeper(wait)

    def _record_sent(self, chat_id: int, action: _Action) -> None:
        now = self._clock()
        self._sent_at.setdefault(chat_id, deque()).append(now)
        if action.edit_key is not None:
            self._last_edit_at[action.edit_key] = now
            _cap_oldest(self._last_edit_at)  # H3: bound dedup state


def _cap_oldest[V](cache: dict[EditKey, V]) -> None:
    # dict preserves insertion order → next(iter()) is the oldest-inserted key.
    while len(cache) > DEDUP_CACHE_MAX:
        del cache[next(iter(cache))]


def _content_hash(kind: str, body: str, markup: InlineKeyboardMarkup | None) -> str:
    # exclude_unset for the same reason as the rich-tree hash above: a markup
    # built from aiogram models may carry unserializable `Default` sentinels.
    markup_repr = (
        markup.model_dump_json(exclude_unset=True) if markup is not None else ""
    )
    return f"{kind}\x00{body}\x00{markup_repr}"
