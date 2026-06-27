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

import asyncpg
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
from lab.services.video_frames import VideoExtractError, extract_montage
from libs.common.timezone import business_today, now_tashkent
from libs.mcp.registry import ToolContext
from libs.models.enums import ManagerRole, Surface
from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error

if TYPE_CHECKING:
    from aiogram import Bot
    from dishka import AsyncContainer
    from redis.asyncio import Redis

    from lab.models.send import LabSend
    from lab.models.snapshot import FileTrail, LabSnapshot
    from lab.repositories.lab_repo import LabEventRow, LabRepository
    from libs.services.claude_process_manager import ClaudeProcessManager
    from libs.templates.claude_banners import ClassifiedError

logger = structlog.get_logger(__name__)

_ACCEPT_VERDICTS = (FileVerdict.ACCEPTED, FileVerdict.ACCEPTED_STALE)
_EDIT_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)
_ERR_THROTTLE_TTL = 3600  # one error-topic line per category per hour (design §4)


class LabIntakeService:
    __slots__ = (
        "_animator",
        "_bot",
        "_container",
        "_operator",
        "_redis",
        "_repo",
        "_video_enabled",
    )

    def __init__(
        self,
        *,
        repo: LabRepository,
        operator: ClaudeProcessManager,
        bot: Bot,
        redis: Redis,
        container: AsyncContainer,
        video_enabled: bool = False,
    ) -> None:
        self._repo = repo
        self._operator = operator
        self._bot = bot
        self._redis = redis
        self._container = container
        self._video_enabled = video_enabled
        self._animator = HeaderAnimator(bot)

    async def record(
        self, *, send_id: int, inp: SlottingInput, operator_id: int
    ) -> dict[str, Any]:
        """The tool's write path (CODE authority): atomically read the snapshot
        under the row lock → apply_slotting → persist (analysis_slotted per filled
        slot, else analysis_rejected). The read-modify-write runs inside one locked
        transaction so concurrent file drops on the same send never lose a fill."""
        captured: dict[str, FileVerdict] = {}

        def mutate(snapshot: LabSnapshot) -> tuple[LabSnapshot, list[LabEventRow]]:
            new_snap, verdict = apply_slotting(
                snapshot,
                inp,
                today=business_today(),
                operator_id=operator_id,
                now=now_tashkent(),
            )
            captured["verdict"] = verdict
            if verdict in _ACCEPT_VERDICTS:
                events: list[LabEventRow] = [
                    (
                        LabEventType.ANALYSIS_SLOTTED,
                        {
                            "file_id": inp.file_id,
                            "panel_item": slot.panel_item,
                            "verdict": verdict.value,
                        },
                        operator_id,
                    )
                    for slot in new_snap.slots
                    if slot.filled and slot.file_id == inp.file_id
                ]
            else:
                events = [
                    (
                        LabEventType.ANALYSIS_REJECTED,
                        {"file_id": inp.file_id, "verdict": verdict.value},
                        operator_id,
                    )
                ]
            return new_snap, events

        new_snap = await self._repo.apply_to_snapshot(send_id, mutate)
        verdict = captured["verdict"]
        filled = sum(1 for slot in new_snap.slots if slot.filled)
        logger.info(
            "lab_analysis_recorded",
            send_id=send_id,
            verdict=verdict.value,
            filled=filled,
            total=len(new_snap.slots),
        )
        return {
            "verdict": verdict.value,
            "filled": filled,
            "total": len(new_snap.slots),
        }

    async def mark_collected(self, send_id: int, *, operator_id: int) -> dict[str, Any]:
        """The final AI «collected» approval: verify completeness, write the
        `collected` event + flip the snapshot flag (idempotent). The check + flip run
        under the row lock so a concurrent record_analysis cannot race the gate."""
        result: dict[str, Any] = {}

        def mutate(snapshot: LabSnapshot) -> tuple[LabSnapshot, list[LabEventRow]]:
            if not is_complete(snapshot):
                result.update(ok=False, reason="not_all_slots_filled")
                return snapshot, []
            if snapshot.collected:
                result.update(ok=True, reason="already_collected")
                return snapshot, []
            new_snap = snapshot.model_copy(
                update={
                    "collected": True,
                    "collected_by": operator_id,
                    "collected_at": now_tashkent(),
                }
            )
            result.update(ok=True)
            return new_snap, [(LabEventType.COLLECTED, {}, operator_id)]

        await self._repo.apply_to_snapshot(send_id, mutate)
        if result.get("ok") and "reason" not in result:
            logger.info("lab_collected", send_id=send_id)
        return result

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
        completeness check. Returns True when the file needs no retry — slotted, a
        terminal rejection (a `FileTrail` entry exists), or video refused in dev
        (no local Bot API server) — and False when it was parked for retry. NEVER
        raises into the supervising caller: any failure (Claude
        down, infra error, a bug) parks the file (on `attempt == 0`) and shows the
        queued line — the file is never lost and the worker is never left in
        silence; the traceback still reaches the error topic. On a poller re-run
        (`attempt > 0`) the poller owns the queue row, so this only edits the
        reply."""
        force_uz()
        scratch = _scratch_path(file_id)
        montage: Path | None = None
        local_video: Path | None = None
        reply_id = reply_message_id
        header_id: int | None = None
        with bound_contextvars(flow_run_id=str(uuid4()), lab_send_id=send_id):
            logger.info("lab_intake_started", file_kind=file_kind, attempt=attempt)
            try:
                if file_kind == "video" and not self._video_enabled:
                    # Dev (no local Bot API server): the >20 MB download is
                    # impossible, so refuse gracefully — never queue, never crash.
                    reply_id = await self._ensure_reply(
                        group_id,
                        thread_id,
                        reply_id,
                        uploading_text=BoardTemplates.video_needs_local_server(),
                    )
                    logger.info("lab_intake_completed", outcome="video_disabled")
                    return True
                if file_kind == "video":
                    reply_id = await self._ensure_reply(
                        group_id,
                        thread_id,
                        reply_id,
                        uploading_text=BoardTemplates.video_uploading(),
                    )
                    # Local Bot API server: get_file returns an absolute on-disk
                    # path on the shared volume; the bytes never stream through us.
                    file = await self._bot.get_file(file_id)
                    if not file.file_path:
                        # No on-disk path means the local server is misconfigured
                        # (or we are wrongly on the cloud session). Fail fast with a
                        # clear cause instead of feeding Path("") → "." to ffmpeg and
                        # parking an opaque, perpetually-retried error.
                        raise VideoExtractError("get_file returned no file_path")
                    local_video = Path(file.file_path)
                    await self._edit(
                        group_id, reply_id, BoardTemplates.video_checking()
                    )
                    logger.info("lab_video_extract_started")
                    montage = await extract_montage(local_video)
                    logger.info(
                        "lab_video_extract_completed",
                        montage_bytes=montage.stat().st_size,
                    )
                    input_path = montage
                else:
                    reply_id = await self._ensure_reply(
                        group_id,
                        thread_id,
                        reply_id,
                        uploading_text=BoardTemplates.uploading(),
                    )
                    await self._bot.download(file_id, destination=str(scratch))
                    await self._edit(group_id, reply_id, BoardTemplates.recognizing())
                    input_path = scratch
                snapshot = await self._repo.read_snapshot(send_id)
                header_id = await self._ensure_header(
                    send_id, group_id, thread_id, snapshot
                )
                if header_id is not None:
                    self._animator.start(
                        send_id,
                        group_id=group_id,
                        message_id=header_id,
                        base_text=header_caption(await self._send(send_id), snapshot),
                    )
                error_text = await self._run_operator(
                    send_id, input_path, file_kind, operator_id, file_id=file_id
                )
                self._animator.stop(send_id)
                snapshot = await self._repo.read_snapshot(send_id)
                trail = _last_trail(snapshot, file_id)
                if trail is not None:
                    # Recorded — even if a non-terminal error event was seen, the
                    # file IS slotted, so this is a success, not a queue.
                    await self._edit(
                        group_id,
                        reply_id,
                        file_reply(trail.verdict, trail.seen_description),
                    )
                    await self._sync_header(send_id, group_id, header_id, snapshot)
                    if is_complete(snapshot) and not snapshot.collected:
                        await self.final_check(
                            send_id, group_id=group_id, operator_id=operator_id
                        )
                    logger.info("lab_intake_completed", outcome=trail.verdict.value)
                    return True
                # Not recorded: Claude down (error_text) or the operator ended
                # without recording (no_trail) — never silently lose the file.
                await self._on_failure(
                    send_id,
                    file_id,
                    file_kind,
                    group_id,
                    thread_id,
                    reply_id,
                    error_text or "no_trail",
                    enqueue=attempt == 0,
                )
                logger.info("lab_intake_completed", outcome="queued")
                return False
            except Exception:
                # Last resort: an unexpected infra error or bug must never lose the
                # file or freeze the reply. Log the traceback (→ error topic), park
                # the file, show the queued line. The poller retries + dead-letters.
                logger.exception("lab_intake_unexpected", attempt=attempt)
                await self._park_unexpected(
                    send_id,
                    file_id,
                    file_kind,
                    group_id,
                    thread_id,
                    reply_id,
                    enqueue=attempt == 0,
                )
                return False
            finally:
                self._animator.stop(send_id)
                _best_effort_unlink(scratch)
                if montage is not None:
                    _best_effort_unlink(montage)
                if local_video is not None:
                    # The shared-volume video, owned by the bot-api uid (matched to
                    # the app uid in compose). Best-effort delete: the poller
                    # re-get_file re-downloads on retry; the periodic sweep
                    # (lab_video_sweep.run_video_sweep_once) is the safety net for
                    # orphans a crash leaves behind.
                    _best_effort_unlink(local_video)

    async def final_check(
        self, send_id: int, *, group_id: int, operator_id: int
    ) -> None:
        """The «collected» approval: a second operator turn that may call
        `mark_collected`. On approval the header goes green."""
        force_uz()
        error_text = await self._run_operator(send_id, None, "final_check", operator_id)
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
    async def _send(self, send_id: int) -> LabSend:
        send = await self._repo.get(send_id)
        if send is None:
            msg = f"lab_send {send_id} vanished mid-intake"
            raise ValueError(msg)
        return send

    async def _ensure_reply(
        self,
        group_id: int,
        thread_id: int,
        reply_id: int | None,
        *,
        uploading_text: str,
    ) -> int:
        if reply_id is not None:
            await self._edit(group_id, reply_id, uploading_text)
            return reply_id
        msg = await self._bot.send_message(
            chat_id=group_id,
            message_thread_id=thread_id,
            text=uploading_text,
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
        category = (
            "credit_limit" if classified.category == "credit_limit" else "transient"
        )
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

            def append_queued(
                snap: LabSnapshot,
            ) -> tuple[LabSnapshot, list[LabEventRow]]:
                event = (
                    LabEventType.FILE_QUEUED,
                    {"file_id": file_id, "category": category},
                    None,
                )
                return snap, [event]

            await self._repo.apply_to_snapshot(send_id, append_queued)
        await self._throttled_error_topic(classified, error_text)
        await self._edit(group_id, reply_id, BoardTemplates.queued_line())

    async def _park_unexpected(
        self,
        send_id: int,
        file_id: str,
        file_kind: str,
        group_id: int,
        thread_id: int,
        reply_id: int | None,
        *,
        enqueue: bool,
    ) -> None:
        """Best-effort park after an unexpected error: enqueue the file (so the
        poller retries) + edit the reply to the queued line, each step suppressed so
        the handler can never raise again. A queued row needs a posted reply to
        anchor on; without one (failure before the placeholder) the file cannot be
        parked and the error-topic traceback is the only record."""
        if reply_id is None:
            return
        if enqueue:
            with contextlib.suppress(asyncpg.PostgresError, asyncpg.InterfaceError):
                await self._repo.enqueue(
                    send_id=send_id,
                    file_id=file_id,
                    file_kind=file_kind,
                    thread_id=thread_id,
                    reply_message_id=reply_id,
                    category="transient",
                )
        with contextlib.suppress(*_EDIT_ERRORS):
            await self._bot.edit_message_text(
                chat_id=group_id,
                message_id=reply_id,
                text=BoardTemplates.queued_line(),
                parse_mode=None,
            )

    async def _throttled_error_topic(
        self, classified: ClassifiedError, error_text: str
    ) -> None:
        category = classified.category
        if await self._redis.set(
            f"lab:err_throttle:{category}", "1", nx=True, ex=_ERR_THROTTLE_TTL
        ):
            log_claude_error(classified, "lab_intake_error", error=error_text)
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


def _best_effort_unlink(path: Path) -> None:
    """Delete a scratch / shared-volume file, NEVER raising (called from `finally`).
    A vanished file is fine (`missing_ok`); any OTHER OSError — e.g. the
    bot-api-uid ≠ app-uid permission error the video-cleanup comment warns about,
    which would silently orphan files on the capped volume — is logged at WARNING
    so the misconfiguration surfaces in the logs instead of only as a full disk."""
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        logger.warning("lab_intake_cleanup_failed", path=str(path), error=str(exc))


def _scratch_path(file_id: str) -> Path:
    safe = "".join(c for c in file_id if c.isalnum() or c in "-_")[:64] or "file"
    return Path(tempfile.gettempdir()) / f"lab_intake_{safe}.bin"


def _last_trail(snapshot: LabSnapshot, file_id: str) -> FileTrail | None:
    for entry in reversed(snapshot.trail):
        if entry.file_id == file_id:
            return entry
    return None


def _build_prompt(
    send: LabSend,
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
        f"- send_id: {send.id}",
        f"- passport_name: {snapshot.passport_name or 'unknown'}",
        f"- today: {business_today().isoformat()}",
        f"- program: {snapshot.program.value}",
        "- arrival: confirmed (file routed only after the ✅ arrival button)",
        f"- collected ({len(filled)}/{len(snapshot.slots)}): "
        f"{', '.join(filled) or '—'}",
        f"- missing: {', '.join(missing) or '—'}",
    ]
    if scratch is not None and file_kind == "video":
        lines += [
            "INPUT:",
            f"Ultrasound video frames (a montage) at {scratch} "
            f"(file_id={file_id}). Read it with read_file: is this an ultrasound, "
            "and which region? Then call record_analysis with "
            f"send_id={send.id}, file_id={file_id} (echo this exact id so the "
            "reply attaches to the video), is_ultrasound=<your judgment>, and the "
            "matching УЗИ slot(s). If it is NOT an ultrasound, set "
            "is_ultrasound=false.",
        ]
    elif scratch is not None:
        lines += [
            "INPUT:",
            f"A {file_kind} file (file_id={file_id}) arrived at {scratch}. Read it "
            f"with read_file, then call record_analysis with "
            f"send_id={send.id} and file_id={file_id} (echo this "
            f"exact file_id so the reply attaches to the right file).",
        ]
    else:
        lines += [
            "INPUT:",
            "Every panel slot is filled. Do the FINAL completeness check — confirm "
            "each slot is closed by the RIGHT analysis (no mis-slot) — and if "
            f"genuinely complete call mark_collected "
            f"(send_id={send.id}).",
        ]
    return "\n".join(lines)
