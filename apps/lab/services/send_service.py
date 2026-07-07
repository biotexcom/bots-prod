"""SendService — post the board card and drive its status transitions.

`create_send` is called by the LAB3 producer and the E2E tests (no permanent bot
command — design §1.2). `mark_came` / `mark_no_show` are driven by the operator's
board buttons. Renders run in `force_uz()` (hard-UZ group). The DB is the source
of truth; this service keeps the Telegram board card in sync with it.
"""

from __future__ import annotations

from collections.abc import Awaitable
from datetime import date
from uuid import uuid4

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from structlog.contextvars import bound_contextvars

from apps.lab.config import LabConfig
from apps.lab.features.board.intake_render import card_caption
from apps.lab.features.board.render import (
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
from libs.core.timezone import business_today
from libs.lab_link import CandidateLabSink, LabNotLoadedError
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService

logger = structlog.get_logger(__name__)


class SendService:
    __slots__ = ("_registry", "_repo", "_sender", "_sink", "_topics")

    def __init__(
        self,
        *,
        repo: LabRepository,
        sender: GroupSender,
        registry: dict[int, LabConfig],
        topic_service: TopicService,
        sink: CandidateLabSink | None = None,
    ) -> None:
        self._repo = repo
        self._sender = sender
        self._registry = registry
        self._topics = topic_service
        self._sink = sink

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
            send = await self._repo.get(send_id)
            assert send is not None
            force_uz()
            msg = await self._sender.send_photo(
                cfg.group_id,
                passport_file_id,
                message_thread_id=cfg.board_topic_id,
                caption=card_caption(send, snapshot, expanded=False),
                reply_markup=card_keyboard(
                    send,
                    place="board",
                    expanded=False,
                    collected=snapshot.collected,
                    jump_url=None,
                ),
                parse_mode=None,
            )
            await self._repo.set_board_message_id(send_id, msg.message_id)
            logger.info("lab_send_created_completed", send_id=send_id)
            return send_id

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
                send, passport_name=snapshot.passport_name, manager=manager
            )
            try:
                await self._sender.edit_forum_topic(
                    cfg.group_id, send.topic_thread_id, name=title
                )
                logger.info("lab_topic_renamed", send_id=send_id, title=title)
            except TelegramBadRequest as exc:
                if "not modified" in exc.message.lower():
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
        send = await self._repo.get(send_id)
        assert send is not None
        await self._edit_board_card(cfg.group_id, send, has_topic=had_topic)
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
            body = BoardTemplates.card_line(
                program_emoji(send.program),
                word,
                format_day_month(send.created_at.date()),
            )
            try:
                await self._sender.edit_message_caption(
                    cfg.group_id,
                    send.board_message_id,
                    body,
                    reply_markup=None,
                )
            except (
                TelegramBadRequest,
                TelegramNotFound,
                TelegramForbiddenError,
            ) as exc:
                # The DB transition already landed — a lost repaint is
                # non-fatal (the base_caption CANCELLED branch self-heals).
                logger.warning("lab_board_edit_failed", error=exc.message)
        logger.info("lab_send_cancelled_completed", send_id=send_id, reason=reason)

    async def _edit_board_card(
        self, group_id: int, send: LabSend, *, has_topic: bool = False
    ) -> None:
        if send.board_message_id is None:
            # A send whose card was never persisted (half-completed create_send) —
            # nothing to repaint; surface the inconsistency rather than no-op.
            logger.warning("lab_board_card_missing_id", send_id=send.id)
            return
        force_uz()
        snapshot = await self._repo.read_snapshot(send.id)
        jump_url = (
            jump_link(group_id, send.topic_thread_id)
            if send.topic_thread_id is not None
            else None
        )
        # The board card is a disposable rendering; a stale/deleted card must not
        # turn a committed status transition into error-topic noise (handlers.md §18).
        # One edit carries BOTH caption and keyboard — an editMessageCaption without
        # reply_markup would strip the buttons (Bot API semantics).
        try:
            await self._sender.edit_message_caption(
                group_id,
                send.board_message_id,
                card_caption(send, snapshot, expanded=False),
                reply_markup=card_keyboard(
                    send,
                    place="board",
                    expanded=False,
                    collected=snapshot.collected,
                    jump_url=jump_url,
                    has_topic=has_topic,
                ),
                parse_mode=None,
            )
        except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError) as exc:
            logger.warning("lab_board_edit_failed", error=exc.message)
