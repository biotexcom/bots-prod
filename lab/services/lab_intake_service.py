"""LabIntakeService — the intake orchestrator (design §1, reuse §2/§5).

`record` / `mark_collected` are the CODE write-paths the MCP tools call (Task 11):
they run the pure slotting authority and persist the snapshot + events. The
fire-and-forget orchestration (`intake_file` / `final_check` — download, operator
run, reply edit, header sync, queue-on-error) is added in Task 13.

The service is resolved by the MCP tool from `ctx.container` = the APP parent
(NEVER the closed REQUEST sub-container — the MCP1 lesson), so it is provided at
APP scope (Task 14).
"""

from __future__ import annotations

import contextlib
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from structlog.contextvars import bound_contextvars

from lab.features.board.intake_render import HeaderAnimator, file_reply, header_caption
from lab.features.board.render import force_uz
from lab.features.board.templates import BoardTemplates
from lab.models.enums import FileVerdict, LabEventType
from lab.services.slotting import SlottingInput, apply_slotting, is_complete
from libs.common.timezone import business_today, now_tashkent
from libs.mcp.registry import ToolContext
from libs.models.enums import ManagerRole, Surface
from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error

if TYPE_CHECKING:
    from aiogram import Bot
    from dishka import AsyncContainer
    from redis.asyncio import Redis

    from lab.models.snapshot import FileTrail, LabSnapshot
    from lab.repositories.lab_repo import LabRepository
    from libs.services.claude_process_manager import ClaudeProcessManager

logger = structlog.get_logger(__name__)

_ACCEPT_VERDICTS = (FileVerdict.ACCEPTED, FileVerdict.ACCEPTED_STALE)
_EDIT_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)
_ERR_THROTTLE_TTL = 3600  # one error-topic line per category per hour (design §4)


class LabIntakeService:
    __slots__ = ("_animator", "_bot", "_container", "_operator", "_redis", "_repo")

    def __init__(
        self,
        *,
        repo: LabRepository,
        operator: ClaudeProcessManager,
        bot: Bot,
        redis: Redis,
        container: AsyncContainer,
    ) -> None:
        self._repo = repo
        self._operator = operator
        self._bot = bot
        self._redis = redis
        self._container = container
        self._animator = HeaderAnimator(bot)

    async def record(
        self, *, send_id: int, inp: SlottingInput, operator_id: int
    ) -> dict[str, Any]:
        """The tool's write path (CODE authority): read snapshot → apply_slotting →
        persist (analysis_slotted per filled slot, else analysis_rejected)."""
        snapshot = await self._repo.read_snapshot(send_id)
        new_snap, verdict = apply_slotting(
            snapshot,
            inp,
            today=business_today(),
            operator_id=operator_id,
            now=now_tashkent(),
        )
        if verdict in _ACCEPT_VERDICTS:
            slotted = [
                slot.panel_item
                for slot in new_snap.slots
                if slot.filled and slot.file_id == inp.file_id
            ]
            events: list[tuple[LabEventType, dict[str, Any], int | None]] = [
                (
                    LabEventType.ANALYSIS_SLOTTED,
                    {"file_id": inp.file_id, "panel_item": pi, "verdict": verdict.value},
                    operator_id,
                )
                for pi in slotted
            ]
        else:
            events = [
                (
                    LabEventType.ANALYSIS_REJECTED,
                    {"file_id": inp.file_id, "verdict": verdict.value},
                    operator_id,
                )
            ]
        await self._repo.write_intake(send_id, new_snap, events)
        filled = sum(1 for slot in new_snap.slots if slot.filled)
        logger.info(
            "lab_analysis_recorded",
            send_id=send_id,
            verdict=verdict.value,
            filled=filled,
            total=len(new_snap.slots),
        )
        return {"verdict": verdict.value, "filled": filled, "total": len(new_snap.slots)}

    async def mark_collected(
        self, send_id: int, *, operator_id: int
    ) -> dict[str, Any]:
        """The final AI «collected» approval: verify completeness, write the
        `collected` event + flip the snapshot flag (idempotent)."""
        snapshot = await self._repo.read_snapshot(send_id)
        if not is_complete(snapshot):
            return {"ok": False, "reason": "not_all_slots_filled"}
        if snapshot.collected:
            return {"ok": True, "reason": "already_collected"}
        new_snap = snapshot.model_copy(
            update={
                "collected": True,
                "collected_by": operator_id,
                "collected_at": now_tashkent(),
            }
        )
        await self._repo.write_intake(
            send_id, new_snap, [(LabEventType.COLLECTED, {}, operator_id)]
        )
        logger.info("lab_collected", send_id=send_id)
        return {"ok": True}

    # ------------------------------------------------------------------ #
    # Orchestration (fire-and-forget per file).                          #
    # ------------------------------------------------------------------ #
    async def intake_file(
        self,
        *,
        send_id: int,
        file_id: str,
        file_kind: str,
        group_id: int,
        thread_id: int,
        operator_id: int,
        reply_message_id: int | None = None,
        attempt: int = 0,
    ) -> bool:
        """Download → placeholder reply → operator run → reply edit → header sync →
        completeness check. Returns True when the file was RESOLVED (accepted or a
        terminal rejection), False when Claude was unavailable. On the first attempt
        a False result parks the file in the queue (NO banner to the lab); on a
        poller re-run (`attempt > 0`) the poller owns the queue row, so this only
        edits the reply. Never raises into the fire-and-forget caller."""
        force_uz()
        scratch = _scratch_path(file_id)
        reply_id = reply_message_id
        with bound_contextvars(flow_run_id=str(uuid4()), lab_send_id=send_id):
            logger.info("lab_intake_started", file_kind=file_kind, attempt=attempt)
            try:
                reply_id = await self._ensure_reply(group_id, thread_id, reply_id)
                await self._bot.download(file_id, destination=str(scratch))
                await self._edit(group_id, reply_id, BoardTemplates.recognizing())
                snapshot = await self._repo.read_snapshot(send_id)
                header_id = await self._ensure_header(send_id, group_id, thread_id, snapshot)
                if header_id is not None:
                    self._animator.start(
                        send_id,
                        group_id=group_id,
                        message_id=header_id,
                        base_text=header_caption(await self._send(send_id), snapshot),
                    )
                error_text = await self._run_operator(
                    send_id, scratch, file_kind, operator_id, file_id=file_id
                )
                self._animator.stop(send_id)
                if error_text:
                    await self._on_failure(
                        send_id, file_id, file_kind, group_id, thread_id, reply_id,
                        error_text, enqueue=attempt == 0,
                    )
                    logger.info("lab_intake_completed", outcome="queued")
                    return False
                snapshot = await self._repo.read_snapshot(send_id)
                trail = _last_trail(snapshot, file_id)
                if trail is None:
                    # Operator ended without recording — never silently lose the
                    # file: park it for a retry + warn (no error topic spam).
                    await self._on_failure(
                        send_id, file_id, file_kind, group_id, thread_id, reply_id,
                        "no_trail", enqueue=attempt == 0,
                    )
                    logger.warning("lab_intake_no_trail")
                    return False
                await self._edit(
                    group_id, reply_id, file_reply(trail.verdict, trail.seen_description)
                )
                await self._sync_header(send_id, group_id, header_id, snapshot)
                if is_complete(snapshot) and not snapshot.collected:
                    await self.final_check(
                        send_id, group_id=group_id, operator_id=operator_id
                    )
                logger.info("lab_intake_completed", outcome=trail.verdict.value)
                return True
            finally:
                self._animator.stop(send_id)
                with contextlib.suppress(OSError):
                    scratch.unlink(missing_ok=True)

    async def final_check(
        self, send_id: int, *, group_id: int, operator_id: int
    ) -> None:
        """The «collected» approval: a second operator turn that may call
        `mark_collected`. On approval the header goes green."""
        force_uz()
        error_text = await self._run_operator(
            send_id, None, "final_check", operator_id
        )
        if error_text:
            logger.warning("lab_final_check_error", error=error_text)
            return
        snapshot = await self._repo.read_snapshot(send_id)
        if snapshot.collected:
            await self._sync_header(
                send_id, group_id, snapshot.header_message_id, snapshot
            )
            logger.info("lab_collected_confirmed", send_id=send_id)

    # ------------------------------------------------------------------ #
    # Private helpers.                                                    #
    # ------------------------------------------------------------------ #
    async def _send(self, send_id: int):  # type: ignore[no-untyped-def]
        send = await self._repo.get(send_id)
        if send is None:
            msg = f"lab_send {send_id} vanished mid-intake"
            raise ValueError(msg)
        return send

    async def _ensure_reply(
        self, group_id: int, thread_id: int, reply_id: int | None
    ) -> int:
        if reply_id is not None:
            await self._edit(group_id, reply_id, BoardTemplates.uploading())
            return reply_id
        msg = await self._bot.send_message(
            chat_id=group_id,
            message_thread_id=thread_id,
            text=BoardTemplates.uploading(),
            parse_mode=None,
        )
        return msg.message_id

    async def _ensure_header(
        self, send_id: int, group_id: int, thread_id: int, snapshot: LabSnapshot
    ) -> int | None:
        if snapshot.header_message_id is not None:
            return snapshot.header_message_id
        try:
            msg = await self._bot.send_message(
                chat_id=group_id,
                message_thread_id=thread_id,
                text=header_caption(await self._send(send_id), snapshot),
                parse_mode=None,
            )
        except _EDIT_ERRORS as exc:
            logger.warning("lab_header_post_failed", error=exc.message)
            return None
        await self._repo.set_header_message_id(send_id, msg.message_id)
        return msg.message_id

    async def _run_operator(
        self,
        send_id: int,
        scratch: Path | None,
        file_kind: str,
        operator_id: int,
        *,
        file_id: str | None = None,
    ) -> str:
        snapshot = await self._repo.read_snapshot(send_id)
        prompt = _build_prompt(
            await self._send(send_id), snapshot, scratch, file_kind, file_id
        )
        ctx = ToolContext(
            telegram_id=operator_id,
            role=ManagerRole.LABORATORY,
            bot=self._bot,
            container=self._container,
            surface=Surface.LAB_OPERATOR,
        )
        error_text = ""
        async with contextlib.aclosing(
            self._operator.send(operator_id, prompt, remember=False, tool_context=ctx)
        ) as stream:
            async for ev in stream:
                if ev.kind == "error":
                    error_text = ev.text
        return error_text

    async def _on_failure(
        self,
        send_id: int,
        file_id: str,
        file_kind: str,
        group_id: int,
        thread_id: int,
        reply_id: int,
        error_text: str,
        *,
        enqueue: bool,
    ) -> None:
        classified = ClaudeBannerTemplates.classify_error(error_text)
        category = "credit_limit" if classified.category == "credit_limit" else "transient"
        if enqueue:
            # First attempt: park the file (the poller owns the row on re-runs).
            await self._repo.enqueue(
                send_id=send_id,
                file_id=file_id,
                file_kind=file_kind,
                thread_id=thread_id,
                reply_message_id=reply_id,
                category=category,
            )
            await self._repo.write_intake(
                send_id,
                await self._repo.read_snapshot(send_id),
                [
                    (
                        LabEventType.FILE_QUEUED,
                        {"file_id": file_id, "category": category},
                        None,
                    )
                ],
            )
        await self._throttled_error_topic(classified, error_text)
        await self._edit(group_id, reply_id, BoardTemplates.queued_line())

    async def _throttled_error_topic(
        self, classified: object, error_text: str
    ) -> None:
        category = getattr(classified, "category", "unknown")
        if await self._redis.set(
            f"lab:err_throttle:{category}", "1", nx=True, ex=_ERR_THROTTLE_TTL
        ):
            log_claude_error(classified, "lab_intake_error", error=error_text)  # type: ignore[arg-type]
        else:
            logger.warning("lab_intake_error_throttled", category=category)

    async def _sync_header(
        self,
        send_id: int,
        group_id: int,
        header_id: int | None,
        snapshot: LabSnapshot,
    ) -> None:
        send = await self._send(send_id)
        force_uz()
        caption = header_caption(send, snapshot)
        if header_id is not None:
            await self._edit(group_id, header_id, caption)
        if send.board_message_id is not None:
            with contextlib.suppress(*_EDIT_ERRORS):
                await self._bot.edit_message_caption(
                    chat_id=group_id,
                    message_id=send.board_message_id,
                    caption=caption,
                    parse_mode=None,
                )

    async def _edit(self, group_id: int, message_id: int, text: str) -> None:
        try:
            await self._bot.edit_message_text(
                chat_id=group_id, message_id=message_id, text=text, parse_mode=None
            )
        except _EDIT_ERRORS as exc:
            logger.warning("lab_intake_edit_failed", error=exc.message)


def _scratch_path(file_id: str) -> Path:
    safe = "".join(c for c in file_id if c.isalnum() or c in "-_")[:64] or "file"
    return Path(tempfile.gettempdir()) / f"lab_intake_{safe}.bin"


def _last_trail(snapshot: LabSnapshot, file_id: str) -> FileTrail | None:
    for entry in reversed(snapshot.trail):
        if entry.file_id == file_id:
            return entry
    return None


def _build_prompt(
    send: object,
    snapshot: LabSnapshot,
    scratch: Path | None,
    file_kind: str,
    file_id: str | None,
) -> str:
    filled = [
        f"{slot.panel_item} ({slot.analysis_name})"
        for slot in snapshot.slots
        if slot.filled
    ]
    missing = [slot.panel_item for slot in snapshot.slots if not slot.filled]
    lines = [
        "STATE:",
        f"- send_id: {getattr(send, 'id', '?')}",
        f"- passport_name: {snapshot.passport_name or 'unknown'}",
        f"- today: {business_today().isoformat()}",
        f"- program: {snapshot.program.value}",
        "- arrival: confirmed (file routed only after the ✅ arrival button)",
        f"- collected ({len(filled)}/{len(snapshot.slots)}): {', '.join(filled) or '—'}",
        f"- missing: {', '.join(missing) or '—'}",
    ]
    if scratch is not None:
        lines += [
            "INPUT:",
            f"A {file_kind} file (file_id={file_id}) arrived at {scratch}. Read it "
            f"with read_file, then call record_analysis with "
            f"send_id={getattr(send, 'id', '?')} and file_id={file_id} (echo this "
            f"exact file_id so the reply attaches to the right file).",
        ]
    else:
        lines += [
            "INPUT:",
            "Every panel slot is filled. Do the FINAL completeness check — confirm "
            "each slot is closed by the RIGHT analysis (no mis-slot) — and if genuinely "
            f"complete call mark_collected (send_id={getattr(send, 'id', '?')}).",
        ]
    return "\n".join(lines)
