"""SendService — post the board card and drive its status transitions.

`create_send` is called by the LAB3 producer and the E2E tests (no permanent bot
command — design §1.2). `mark_came` / `mark_no_show` are driven by the operator's
board buttons. Renders run in `force_uz()` (hard-UZ group). The DB is the source
of truth; this service keeps the Telegram board card in sync with it.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from datetime import date
from typing import TYPE_CHECKING
from uuid import uuid4

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramRetryAfter,
    TelegramServerError,
)
from redis.exceptions import RedisError
from structlog.contextvars import bound_contextvars

from apps.lab.config import LabConfig
from apps.lab.features.board.card_ops import (
    edit_card_caption,
    edit_card_caption_raw,
    post_card_photo,
)
from apps.lab.features.board.render import (
    PROGRAM_TOPIC_ICON,
    card_keyboard,
    force_uz,
    jump_link,
    program_emoji,
    topic_title,
)
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabEventType, LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from libs.core.date_format import format_day_month
from libs.core.timezone import TASHKENT, business_today
from libs.lab_link import CandidateLabSink, LabNotLoadedError
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import GENERAL_THREAD_ID, TopicService

if TYPE_CHECKING:
    from apps.lab.models.snapshot import LabSnapshot
    from apps.lab.services.board_service import BoardService

logger = structlog.get_logger(__name__)

# Strong-ref set so the eager-topic anchor f&f tasks aren't GC'd mid-flight
# (async-python-patterns); the done-callback discards + surfaces any escaped fault.
_ANCHOR_TASKS: set[asyncio.Task[None]] = set()


def _log_anchor_task(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        # post_topic_anchor's card edits swallow benign _EDIT_ERRORS; anything
        # reaching here is an unexpected fault that must hit the error topic.
        logger.error("lab_topic_anchor_task_failed", error=str(exc), exc_info=exc)


async def drain_pending_anchor_tasks() -> None:
    """Await the eager-topic anchor f&f tasks (E2E teardown — testing.md §21)."""
    if _ANCHOR_TASKS:
        await asyncio.gather(*_ANCHOR_TASKS, return_exceptions=True)


class SendService:
    __slots__ = ("_board", "_registry", "_repo", "_sender", "_sink", "_topics")

    def __init__(
        self,
        *,
        repo: LabRepository,
        sender: GroupSender,
        registry: dict[int, LabConfig],
        topic_service: TopicService,
        sink: CandidateLabSink | None = None,
        board: BoardService | None = None,
    ) -> None:
        self._repo = repo
        self._sender = sender
        self._registry = registry
        self._topics = topic_service
        self._sink = sink
        # item 6: the eager topic reuses BoardService.post_topic_anchor. Optional so
        # unit tests that never exercise the eager path stay light (None → lazy only).
        self._board = board

    async def _report_milestone(self, send_id: int, call: Awaitable[None]) -> None:
        """Await one sink call AFTER the lab's own transaction committed
        (§D-4.1). ANY failure is logged loud + swallowed — the milestone is
        replayable from lab_events and the lab UI must keep working."""
        try:
            await call
        except Exception:
            logger.exception("lab_sink_write_failed", send_id=send_id)

    async def create_send(
        self,
        *,
        lab_id: int,
        program: LabProgram,
        passport_file_id: str,
        passport_name: str | None = None,
        contact_id: int | None = None,
        appointment_date: date | None = None,
        note_uz: str | None = None,
    ) -> int:
        """Insert a send and post its state-1 card into the lab board topic. Seeds
        the typed snapshot (program + passport_name + one empty slot per panel item)
        so the first intake's STATE is complete (design §2.1)."""
        with bound_contextvars(flow_run_id=str(uuid4())):
            logger.info("lab_send_created_started", lab_id=lab_id, program=program)
            cfg = self._registry.get(lab_id)
            if cfg is None:
                # Distinct type (NOT KeyError) so the producer tool's clean
                # "restart required" refusal can never swallow a deep KeyError
                # from the snapshot/board path AFTER the row is committed.
                raise LabNotLoadedError(f"lab {lab_id} not in the boot registry")
            send_id = await self._repo.create_send(
                lab_id=lab_id,
                program=program,
                passport_file_id=passport_file_id,
                contact_id=contact_id,
                appointment_date=appointment_date,
                note_uz=note_uz,
            )
            snapshot = build_initial_snapshot(program, passport_name)
            await self._repo.set_snapshot(send_id, snapshot)
            await self.ensure_send_surface(send_id, resumed=False, snapshot=snapshot)
            logger.info("lab_send_created_completed", send_id=send_id)
            return send_id

    async def ensure_send_surface(
        self,
        send_id: int,
        *,
        resumed: bool = True,
        snapshot: LabSnapshot | None = None,
    ) -> None:
        """fix-1 F2-27/F2-28: (re)post the send's surface half — each step
        consults persisted state and fills ONLY the gap, so any retry (the
        fix-3 F2-29 background sender is the coming caller) never duplicates
        a board card or a topic. `snapshot` lets `create_send` hand over the
        one it just built, keeping the happy path free of an extra read."""
        send = await self._repo.get(send_id)
        assert send is not None
        cfg = self._registry.get(send.lab_id)
        if cfg is None:
            raise LabNotLoadedError(f"lab {send.lab_id} not in the boot registry")
        if snapshot is None:
            snapshot = await self._repo.read_snapshot(send_id)
        manager = await self._repo.manager_pseudonym(send_id)
        force_uz()
        board_message_id = send.board_message_id
        if board_message_id is None:
            msg = await post_card_photo(
                self._sender,
                group_id=cfg.group_id,
                thread_id=GENERAL_THREAD_ID,  # item 13: the board lives in General
                photo=send.passport_file_id,
                send=send,
                snapshot=snapshot,
                place="board",
                expanded=False,
                jump_url=None,
                manager=manager,
            )
            board_message_id = msg.message_id
            await self._repo.set_board_message_id(send_id, board_message_id)
            logger.info("lab_send_surface_posted", send_id=send_id, resumed=resumed)
        if send.topic_thread_id is None:
            await self._maybe_eager_topic(
                send,
                cfg,
                snapshot,
                manager,
                board_message_id=board_message_id,
            )

    async def _maybe_eager_topic(
        self,
        send: LabSend,
        cfg: LabConfig,
        snapshot: LabSnapshot,
        manager: str | None,
        *,
        board_message_id: int,
    ) -> None:
        """Item 6: eagerly create the personal topic on the fast path so the board
        card's 📂 greens the instant the girl is sent; the heavy passport-card body
        (pin + header) is deferred to a supervised f&f anchor. Any Telegram failure
        degrades to the lazy 🔵 button — the send NEVER fails on eager-create."""
        if self._board is None:
            return
        try:
            thread_id = await self._topics.ensure_personal_topic(
                group_id=cfg.group_id,
                key=f"send:{send.id}",
                name=topic_title(
                    send,
                    passport_name=snapshot.passport_name,
                    manager=manager,
                    collected=snapshot.collected,
                ),
                icon_custom_emoji_id=PROGRAM_TOPIC_ICON[send.program],
            )
            await self._repo.set_topic_thread(
                send.id, thread_id, restored=False, created_by=0
            )
        except (
            TelegramBadRequest,
            TelegramForbiddenError,
            TelegramRetryAfter,
            TelegramNetworkError,
            TelegramServerError,
        ) as exc:
            # RetryAfter is normally absorbed by GroupSender's worker; catching it
            # here is defensive (e.g. the bot lost can_manage_topics). Network/5xx
            # transients degrade too — the send is already committed and the card
            # posted, so an escape here would fail the WHOLE producer tool call
            # AFTER the lab side went live (cross-system divergence + a retried
            # send_to_lab = duplicate send). The lazy 🔵 press retries creation.
            logger.warning("lab_topic_eager_failed", send_id=send.id, error=exc.message)
            return
        except (RedisError, TimeoutError) as exc:
            # ensure_personal_topic's topic-key cache/lock lives in Redis. Redis
            # down = infra incident (error topic must see it), but the committed
            # send still must not fail — same lazy-🔵 degradation.
            logger.exception("lab_topic_eager_failed", send_id=send.id, error=str(exc))
            return
        logger.info("lab_topic_eager_created", send_id=send.id, thread_id=thread_id)
        # Defer the heavy anchor body (pinned card + pin + header id). The thread is
        # already bound above (early) — the anchor never re-binds, so topic_created
        # fired exactly once.
        task = asyncio.create_task(
            self._board.post_topic_anchor(
                send, cfg, thread_id, snapshot, manager, restored=False
            )
        )
        _ANCHOR_TASKS.add(task)
        task.add_done_callback(_ANCHOR_TASKS.discard)
        task.add_done_callback(_log_anchor_task)
        # Green the board 📂 now (the topic EXISTS) — best-effort; a repaint miss
        # self-heals when the operator presses (on_topic repaints on open).
        force_uz()
        jump_url = jump_link(cfg.group_id, thread_id)
        try:
            await self._sender.edit_message_reply_markup(
                cfg.group_id,
                board_message_id,
                card_keyboard(
                    send,
                    place="board",
                    expanded=False,
                    collected=snapshot.collected,
                    jump_url=jump_url,
                ),
            )
        except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError) as exc:
            # Never silent: a malformed keyboard would otherwise hide forever
            # behind the self-heal (on_topic repaints via a DIFFERENT path).
            logger.warning(
                "lab_board_green_repaint_failed", send_id=send.id, error=exc.message
            )

    async def mark_came(self, send_id: int, *, operator_id: int) -> None:
        logger.info("lab_came_started", send_id=send_id)
        await self._repo.mark_came(send_id, created_by=operator_id)
        send = await self._repo.get(send_id)
        assert send is not None
        cfg = self._registry[send.lab_id]
        await self._edit_board_card(cfg.group_id, send)
        if send.topic_thread_id is not None:
            # board ↔ topic sync: reflect arrival in the personal topic title.
            # Rename-only — OMIT icon_custom_emoji_id (None = keep the program icon;
            # "" would strip it). A no-op rename is quiet (design §4.12).
            force_uz()
            snapshot = await self._repo.read_snapshot(send_id)
            manager = await self._repo.manager_pseudonym(send_id)
            title = topic_title(
                send,
                passport_name=snapshot.passport_name,
                manager=manager,
                collected=snapshot.collected,
            )
            try:
                await self._sender.edit_forum_topic(
                    cfg.group_id, send.topic_thread_id, name=title
                )
                logger.info("lab_topic_renamed", send_id=send_id, title=title)
            except TelegramBadRequest as exc:
                # Both server spellings («… is not modified» / TOPIC_NOT_MODIFIED).
                low = exc.message.lower()
                if "not modified" in low or "not_modified" in low:
                    logger.debug("lab_topic_rename_noop", send_id=send_id)
                else:
                    logger.warning("lab_board_edit_failed", error=exc.message)
            except (TelegramNotFound, TelegramForbiddenError) as exc:
                # The topic may have been swept between fetch and edit — the DB
                # transition already landed, so a lost title repaint is non-fatal.
                logger.warning("lab_board_edit_failed", error=exc.message)
        if self._sink is not None and send.contact_id is not None:
            await self._report_milestone(
                send_id,
                self._sink.lab_came(
                    contact_id=send.contact_id,
                    send_id=send_id,
                    came_on=business_today(),
                ),
            )
        logger.info("lab_came_completed", send_id=send_id)

    async def mark_no_show(self, send_id: int, *, operator_id: int) -> None:
        logger.info("lab_no_show_started", send_id=send_id)
        before = await self._repo.get(send_id)
        assert before is not None
        cfg = self._registry[before.lab_id]
        await self._repo.mark_no_show(send_id, created_by=operator_id)
        # Immediate topic delete (design §3.3) when a live topic exists.
        if before.topic_thread_id is not None:
            ok = await self._topics.delete_topic(
                group_id=cfg.group_id, thread_id=before.topic_thread_id
            )
            if ok:
                await self._topics.forget_thread(
                    group_id=cfg.group_id, key=f"send:{send_id}"
                )
                await self._repo.mark_topic_swept(send_id)
        had_topic = await self._repo.has_event(send_id, LabEventType.TOPIC_CREATED)
        closed_at = await self._repo.closed_at(send_id)
        send = await self._repo.get(send_id)
        assert send is not None
        await self._edit_board_card(
            cfg.group_id,
            send,
            has_topic=had_topic,
            closed_at=closed_at.astimezone(TASHKENT).date() if closed_at else None,
        )
        if self._sink is not None and send.contact_id is not None:
            await self._report_milestone(
                send_id,
                self._sink.lab_no_show(
                    contact_id=send.contact_id,
                    send_id=send_id,
                    on_date=business_today(),
                ),
            )
        logger.info("lab_no_show_completed", send_id=send_id)

    async def cancel_send(self, send_id: int, *, reason: str) -> None:
        """1d №6: cancel a send (reschedule re-dispatch / reasoned close) —
        idempotent + loud. The board caption flips to the per-reason word,
        the keyboard dies, a live topic is deleted (the mark_no_show pattern
        verbatim)."""
        logger.info("lab_send_cancelled_started", send_id=send_id, reason=reason)
        send = await self._repo.get(send_id)
        assert send is not None
        if send.status is LabSendStatus.CANCELLED:
            logger.info("lab_send_cancel_noop", send_id=send_id)
            return
        cfg = self._registry[send.lab_id]
        await self._repo.mark_cancelled(send_id, reason=reason, created_by=0)
        if send.topic_thread_id is not None:
            ok = await self._topics.delete_topic(
                group_id=cfg.group_id, thread_id=send.topic_thread_id
            )
            if ok:
                await self._topics.forget_thread(
                    group_id=cfg.group_id, key=f"send:{send_id}"
                )
                await self._repo.mark_topic_swept(send_id)
        if send.board_message_id is not None:
            force_uz()
            word = (
                BoardTemplates.cancelled_rescheduled()
                if reason == "rescheduled"
                else BoardTemplates.cancelled_by_manager()
            )
            closed_at = await self._repo.closed_at(send_id)
            close_date = (
                closed_at.astimezone(TASHKENT).date()
                if closed_at
                else send.created_at.date()
            )
            body = BoardTemplates.card_line(
                program_emoji(send.program),
                word,
                format_day_month(close_date),
            )
            # Tombstone edit routes through card_ops (dry pilot rule) — the helper
            # owns the _EDIT_ERRORS suppress+warn; kb=None strips the keyboard.
            # body is HTML-safe (emoji + fixed template word + date, no free field);
            # card_ops renders HTML per the lab card boundary (fix-2a §4.14).
            await edit_card_caption_raw(
                self._sender,
                cfg.group_id,
                send.board_message_id,
                body,
                None,
            )
        logger.info("lab_send_cancelled_completed", send_id=send_id, reason=reason)

    async def _edit_board_card(
        self,
        group_id: int,
        send: LabSend,
        *,
        has_topic: bool = False,
        closed_at: date | None = None,
    ) -> None:
        if send.board_message_id is None:
            # A send whose card was never persisted (half-completed create_send) —
            # nothing to repaint; surface the inconsistency rather than no-op.
            logger.warning("lab_board_card_missing_id", send_id=send.id)
            return
        force_uz()
        snapshot = await self._repo.read_snapshot(send.id)
        manager = await self._repo.manager_pseudonym(send.id)
        jump_url = (
            jump_link(group_id, send.topic_thread_id)
            if send.topic_thread_id is not None
            else None
        )
        # The board card is a disposable rendering; a stale/deleted card must not
        # turn a committed status transition into error-topic noise (handlers.md §18).
        # One edit carries BOTH caption and keyboard — an editMessageCaption without
        # reply_markup would strip the buttons (Bot API semantics).
        await edit_card_caption(
            self._sender,
            group_id=group_id,
            message_id=send.board_message_id,
            send=send,
            snapshot=snapshot,
            place="board",
            expanded=False,
            jump_url=jump_url,
            has_topic=has_topic,
            closed_at=closed_at,
            manager=manager,
        )
