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
import dataclasses
import tempfile
from datetime import timedelta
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

from apps.lab.config import LabConfig
from apps.lab.features.board.intake_render import (
    HeaderAnimator,
    file_reply,
    header_caption,
)
from apps.lab.features.board.render import force_uz
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import FileVerdict, LabEventType
from apps.lab.models.snapshot import deviations as snapshot_deviations
from apps.lab.services.intake_queue_poller import RETRY_TRANSIENT_S, retry_seconds
from apps.lab.services.slotting import SlottingInput, apply_slotting, is_complete
from libs.core.timezone import business_today, now_tashkent
from libs.lab_link import CandidateLabSink
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import FileSource, Surface
from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error
from libs.vision.frames import VideoExtractError

if TYPE_CHECKING:
    from aiogram import Bot
    from dishka import AsyncContainer
    from redis.asyncio import Redis

    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import FileTrail, LabSnapshot
    from apps.lab.repositories.lab_repo import LabEventRow, LabRepository
    from libs.files.capture import FileCaptureService
    from libs.llm.engine.claude_process_manager import ClaudeProcessManager
    from libs.telegram.group_sender import GroupSender
    from libs.templates.claude_banners import ClassifiedError

logger = structlog.get_logger(__name__)

# ACCEPTED_STALE: legacy-read only (fix-1 D4) — kept so pre-existing LAB dev
# trails still count as accepted; NO writer emits it (drift-locked).
_ACCEPT_VERDICTS = (FileVerdict.ACCEPTED, FileVerdict.ACCEPTED_STALE)
_EDIT_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)
_ERR_THROTTLE_TTL = 3600  # one error-topic line per category per hour (design §4)
# fix-1 Change D: the journal row comes due JOURNAL_GRACE_S after capture — a
# crash anywhere later means the poller finds the file (never a silent strand).
JOURNAL_GRACE_S = 300


class LabIntakeService:
    __slots__ = (
        "_animator",
        "_bot",
        "_capture",
        "_container",
        "_operator",
        "_redis",
        "_registry",
        "_repo",
        "_sender",
        "_sink",
    )

    def __init__(
        self,
        *,
        repo: LabRepository,
        operator: ClaudeProcessManager,
        bot: Bot,
        redis: Redis,
        container: AsyncContainer,
        capture: FileCaptureService,
        sender: GroupSender,
        sink: CandidateLabSink | None = None,
        registry: dict[int, LabConfig] | None = None,
    ) -> None:
        self._repo = repo
        self._operator = operator
        self._bot = bot
        self._redis = redis
        self._container = container
        self._capture = capture
        self._sender = sender
        self._sink = sink
        # 1d §9А(в): lab_source = the registry lab name (CODE-supplied).
        self._registry = registry or {}
        # All lab-group I/O rides the flood-aware sender (design §4.1).
        self._animator = HeaderAnimator(sender)

    async def record(
        self,
        *,
        send_id: int,
        inp: SlottingInput,
        operator_id: int,
        file_kind: str | None = None,
    ) -> dict[str, Any]:
        """The tool's write path (CODE authority): atomically read the snapshot
        under the row lock → apply_slotting → persist (analysis_slotted per filled
        slot, else analysis_rejected). The read-modify-write runs inside one locked
        transaction so concurrent file drops on the same send never lose a fill."""
        captured: dict[str, FileVerdict] = {}
        send = await self._repo.get(send_id)
        cfg = self._registry.get(send.lab_id) if send is not None else None
        if cfg is not None and inp.lab_source is None:
            # §9А(в): lab_source is CODE-supplied — never a model arg.
            inp = dataclasses.replace(inp, lab_source=cfg.name)

        def mutate(snapshot: LabSnapshot) -> tuple[LabSnapshot, list[LabEventRow]]:
            new_snap, verdict = apply_slotting(
                snapshot,
                inp,
                today=business_today(),
                operator_id=operator_id,
                now=now_tashkent(),
                file_kind=file_kind,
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
        # Kept OUTSIDE `result` — the tool relays `result` verbatim, a snapshot
        # object leaking into it would break the tool's JSON serialization.
        collected_snap: list[LabSnapshot] = []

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
            collected_snap.append(new_snap)
            return new_snap, [(LabEventType.COLLECTED, {}, operator_id)]

        await self._repo.apply_to_snapshot(send_id, mutate)
        if result.get("ok") and "reason" not in result:
            logger.info("lab_collected", send_id=send_id)
            await self._report_collected(send_id, collected_snap[-1])
        return result

    async def _report_collected(self, send_id: int, snap: LabSnapshot) -> None:
        """Sink call AFTER the collected transaction committed (§D-4.1): the
        girl's card flips 🟢 with the deviations block. ANY failure is logged
        loud + swallowed — replayable from lab_events, lab UI keeps working."""
        if self._sink is None:
            return
        try:
            send = await self._repo.get(send_id)
            if send is None or send.contact_id is None:
                return  # pre-1c send — no linked girl to report to
            await self._sink.analyses_collected(
                contact_id=send.contact_id,
                send_id=send_id,
                collected_on=business_today(),
                deviations=[
                    {
                        "panel_item": panel_item,
                        "name": p.name,
                        "value": p.value,
                        "unit": p.unit,
                        "reference": p.reference,
                        "flag": p.flag,
                        # Task 17 §9А(в): provenance rides to the manager too.
                        "ref_version": p.ref_version,
                        "extraction_confidence": p.extraction_confidence,
                        "needs_review": p.needs_review,
                    }
                    for panel_item, p in snapshot_deviations(snap)
                ],
            )
        except Exception:
            logger.exception("lab_sink_write_failed", send_id=send_id)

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
        mime: str = "application/octet-stream",
        reply_message_id: int | None = None,
        attempt: int = 0,
    ) -> bool:
        """Download → placeholder reply → operator run → reply edit → header sync →
        completeness check. Returns True when the file needs no retry — slotted or a
        terminal rejection (a `FileTrail` entry exists) — and False when it was
        parked for retry. NEVER raises into the supervising caller: any failure once
        the journal row exists (Claude down, infra error, a bug) parks the file (on
        `attempt == 0`) and shows the queued line — the file is never lost and the
        worker is never left in silence; the traceback still reaches the error topic.
        A failure BEFORE the journal row (download) fails fast — nothing to re-run yet
        (Change B/D). On a poller re-run (`attempt > 0`) the poller owns the queue row,
        so this only edits the reply."""
        force_uz()
        scratch = _scratch_path(file_id)
        local_file: Path | None = None
        reply_id = reply_message_id
        header_id: int | None = None
        queue_id: int | None = None
        with bound_contextvars(flow_run_id=str(uuid4()), lab_send_id=send_id):
            logger.info("lab_intake_started", file_kind=file_kind, attempt=attempt)
            try:
                # 1. DOWNLOAD — no UI yet (Change B): nothing to lose a file over.
                if file_kind == "video":
                    # Local Bot API server: get_file returns an absolute on-disk
                    # path on the shared volume; the bytes never stream through us.
                    file = await self._bot.get_file(file_id)
                    if not file.file_path:
                        # No on-disk path means the local server is misconfigured
                        # (or we are wrongly on the cloud session). Fail fast with a
                        # clear cause instead of capturing Path("") and parking an
                        # opaque, perpetually-retried error.
                        raise VideoExtractError("get_file returned no file_path")
                    local_file = Path(file.file_path)
                    # 1a: capture the RAW video (Gemini reads gs:// natively — no
                    # montage here; the montage now lives only in the Claude
                    # fallback reader). Streams to GCS; bytes never load in memory.
                    capture_path = local_file
                else:
                    file = await self._bot.get_file(file_id)
                    if file.file_path and Path(file.file_path).is_absolute():
                        # Local Bot API server: the file already sits on the shared
                        # volume at an absolute path. Capture it so `finally` deletes
                        # the server copy (cloud mode returns a RELATIVE path → no
                        # on-disk copy to clean).
                        local_file = Path(file.file_path)
                    await self._bot.download(file, destination=str(scratch))
                    capture_path = scratch
                # 2. CAPTURE — archive-first (Change B): one files row + one GCS blob
                # per inbound file, BEFORE any UI. contact_id is NULL at lab intake
                # (LabSend is passport-keyed, not contacts-keyed — 1a §4.1/D2). ONLY
                # on attempt 0: a poller re-run must NOT re-capture — that would
                # insert a duplicate row + blob and (worse) a fresh row shadows the
                # attempt-0 row via by_telegram_file_id's ORDER BY id DESC, so a retry
                # whose GCS put fails would mask an already-archived good blob and
                # turn a readable file unreadable. Re-uploading a row left with
                # gs_uri=NULL after a failed attempt-0 put is the 1d orphan-GCS job.
                if attempt == 0:
                    await self._capture.capture(
                        local_path=capture_path,
                        file_id=file_id,
                        source=FileSource.LAB,
                        contact_id=None,
                        created_by=operator_id,
                        mime=mime,
                    )
                    # 3. JOURNAL — the row exists BEFORE any UI/operator (Change D):
                    # a crash anywhere later → the poller claims this overdue row.
                    # reply anchor starts NULL, filled once the placeholder posts.
                    queue_id = await self._repo.enqueue(
                        send_id=send_id,
                        file_id=file_id,
                        file_kind=file_kind,
                        thread_id=thread_id,
                        reply_message_id=reply_id,
                        category="transient",
                        next_attempt_at=now_tashkent()
                        + timedelta(seconds=JOURNAL_GRACE_S),
                    )
                    logger.info("lab_intake_journaled", queue_id=queue_id)
                # 4. PLACEHOLDER — rides the sender, cannot 429 into the catch-all.
                # Posts recognizing/video_checking directly (the download+capture
                # already happened; there is no separate «uploading» stage now). On a
                # poller re-run reply_id is set, so this edits the existing reply.
                placeholder = (
                    BoardTemplates.video_checking()
                    if file_kind == "video"
                    else BoardTemplates.recognizing()
                )
                reply_id = await self._ensure_reply(
                    group_id, thread_id, reply_id, uploading_text=placeholder
                )
                if queue_id is not None:
                    await self._repo.set_queue_reply(queue_id, reply_id)
                # 5. HEADER + ANIMATOR + OPERATOR.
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
                    send_id, file_kind, operator_id, file_id=file_id
                )
                self._animator.stop(send_id)
                snapshot = await self._repo.read_snapshot(send_id)
                trail = _last_trail(snapshot, file_id)
                if trail is not None:
                    # Recorded — even if a non-terminal error event was seen, the
                    # file IS slotted, so this is a success, not a queue.
                    try:
                        await self._edit(
                            group_id,
                            reply_id,
                            file_reply(trail.verdict, trail.seen_description),
                        )
                        await self._sync_header(
                            send_id, group_id, header_id, snapshot
                        )
                    except Exception:
                        # A recorded file is NEVER parked (#11): a RENDER failure is
                        # loud, not queued — and it must not skip the completeness
                        # check + mark_done below (the last file still needs them).
                        logger.exception("lab_intake_render_failed")
                    # final_check + mark_done ride their OWN guard: a recorded file is
                    # never parked (#11), so an unexpected raise HERE (operator stream,
                    # asyncpg) must stay loud, not fall through to the outer catch-all's
                    # re-due. If mark_done is missed the row stays 'queued' and the
                    # poller repaints from the trail + marks it done (no paid re-run).
                    try:
                        if is_complete(snapshot) and not snapshot.collected:
                            await self.final_check(
                                send_id, group_id=group_id, operator_id=operator_id
                            )
                        if queue_id is not None:
                            await self._repo.mark_done(queue_id)
                    except Exception:
                        logger.exception("lab_intake_render_failed")
                    logger.info("lab_intake_completed", outcome=trail.verdict.value)
                    return True
                if error_text:
                    # Real engine failure — park (re-due) the journal row + surface.
                    await self._on_failure(
                        send_id,
                        file_id,
                        file_kind,
                        group_id,
                        thread_id,
                        reply_id,
                        error_text,
                        queue_id=queue_id,
                    )
                    logger.info("lab_intake_completed", outcome="queued")
                    return False
                # Clean turn, nothing recorded: the operator handled it as a dialog
                # (or a brain gap) — last-resort reply, NO paid re-run (#12E).
                logger.warning("lab_intake_no_trail", file_id=file_id)
                await self._edit(
                    group_id, reply_id, BoardTemplates.could_not_process()
                )
                if queue_id is not None:
                    await self._repo.mark_done(queue_id)
                logger.info("lab_intake_completed", outcome="no_trail_fallback")
                return True
            except Exception:
                # Last resort: an unexpected infra error or bug must never lose the
                # file or freeze the reply. Log the traceback (→ error topic), re-due
                # the journal row (if one exists), show the queued line. The poller
                # retries + dead-letters. With no journal row (queue_id is None — a
                # failure before the enqueue) there is nothing for the poller to claim;
                # capture may already have archived a blob, which the 1d orphan-GCS
                # job reconciles — the error-topic traceback is the record (Change B/D).
                logger.exception("lab_intake_unexpected", attempt=attempt)
                await self._park_unexpected(
                    send_id,
                    file_id,
                    file_kind,
                    group_id,
                    thread_id,
                    reply_id,
                    queue_id=queue_id,
                )
                return False
            finally:
                self._animator.stop(send_id)
                _best_effort_unlink(scratch)
                if local_file is not None:
                    # The shared-volume copy the local Bot API server wrote (video,
                    # photo, or PDF), owned by the bot-api uid (matched to the app
                    # uid in compose). Best-effort delete: getFile re-downloads on a
                    # poller retry; lab_orphan_sweep is the safety net for orphans a
                    # crash leaves behind.
                    _best_effort_unlink(local_file)

    async def repaint_from_trail(
        self,
        *,
        send_id: int,
        file_id: str,
        group_id: int,
        thread_id: int,
        reply_id: int | None,
        operator_id: int,
    ) -> bool:
        """#12C: a queued row whose file ALREADY has a trail is a RENDER debt, not
        a processing debt — repaint from the trail, never re-run the paid operator.
        Idempotent by construction. Returns True (repainted) / False (no trail)."""
        force_uz()
        snapshot = await self._repo.read_snapshot(send_id)
        trail = _last_trail(snapshot, file_id)
        if trail is None:
            return False
        with bound_contextvars(lab_send_id=send_id):
            await self._ensure_reply(
                group_id,
                thread_id,
                reply_id,
                uploading_text=file_reply(trail.verdict, trail.seen_description),
            )
            await self._sync_header(
                send_id, group_id, snapshot.header_message_id, snapshot
            )
            if is_complete(snapshot) and not snapshot.collected:
                await self.final_check(
                    send_id, group_id=group_id, operator_id=operator_id
                )
        return True

    async def final_check(
        self, send_id: int, *, group_id: int, operator_id: int
    ) -> None:
        """The «collected» approval: a second operator turn that may call
        `mark_collected`. On approval the header goes green."""
        force_uz()
        error_text = await self._run_operator(send_id, "final_check", operator_id)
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
        msg = await self._sender.send_message(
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
            msg = await self._sender.send_message(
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
        file_kind: str,
        operator_id: int,
        *,
        file_id: str | None = None,
    ) -> str:
        snapshot = await self._repo.read_snapshot(send_id)
        prompt = _build_prompt(await self._send(send_id), snapshot, file_kind, file_id)
        ctx = ToolContext(
            telegram_id=operator_id,
            role=None,
            bot=self._bot,
            container=self._container,
            surface=Surface.LAB_OPERATOR,
            file_kind=file_kind,
            # Deterministic FileRef resolution (1a §4.1/D1): read_file resolves the
            # captured files row by this id, never the model's echoed text.
            file_id=file_id,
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
        queue_id: int | None,
    ) -> None:
        classified = ClaudeBannerTemplates.classify_error(error_text)
        category = (
            "credit_limit" if classified.category == "credit_limit" else "transient"
        )
        if queue_id is not None:
            # Attempt 0 owns its journal row: re-due it (never a second INSERT —
            # one row per file, Change D). On a poller re-run queue_id is None and
            # the poller owns the row's attempts/next_attempt.
            seconds = retry_seconds(category)
            await self._repo.redue(
                queue_id,
                next_attempt_at=now_tashkent() + timedelta(seconds=seconds),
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
        queue_id: int | None,
    ) -> None:
        """Best-effort park after an unexpected error: re-due the journal row (so the
        poller retries) + edit the reply to the queued line, each step suppressed so
        the handler can never raise again. A failure BEFORE the enqueue leaves queue_id
        None — no journal row for the poller to claim, so there is nothing to re-run (a
        capture that already ran is reconciled by the 1d orphan-GCS job); the
        error-topic traceback is the only record."""
        if queue_id is not None:
            with contextlib.suppress(asyncpg.PostgresError, asyncpg.InterfaceError):
                await self._repo.redue(
                    queue_id,
                    next_attempt_at=now_tashkent()
                    + timedelta(seconds=RETRY_TRANSIENT_S),
                    category="transient",
                )
        if reply_id is not None:
            with contextlib.suppress(*_EDIT_ERRORS):
                await self._sender.edit_message_text(
                    group_id,
                    reply_id,
                    BoardTemplates.queued_line(),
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
                await self._sender.edit_message_caption(
                    group_id,
                    send.board_message_id,
                    caption,
                    parse_mode=None,
                )

    async def _edit(self, group_id: int, message_id: int, text: str) -> None:
        try:
            await self._sender.edit_message_text(
                group_id, message_id, text, parse_mode=None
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
    # 1a: the file lives in the capture archive; read_file resolves it by the
    # code-supplied file_id (ctx.file_id) — the prompt no longer names a disk path.
    if file_kind == "final_check":
        lines += [
            "INPUT:",
            "Every panel slot is filled. Do the FINAL completeness check — confirm "
            "each slot is closed by the RIGHT analysis (no mis-slot) — and if "
            f"genuinely complete call mark_collected "
            f"(send_id={send.id}).",
        ]
    elif file_kind == "video":
        lines += [
            "INPUT:",
            f"An ultrasound video (file_id={file_id}) arrived. Read it with "
            "read_file: is this an ultrasound, and which region? Then call "
            f"record_analysis with send_id={send.id}, file_id={file_id} (echo this "
            "exact id so the reply attaches to the video), is_ultrasound=<your "
            "judgment>, and the matching УЗИ slot(s). If it is NOT an ultrasound, "
            "set is_ultrasound=false.",
        ]
    else:
        lines += [
            "INPUT:",
            f"A {file_kind} file (file_id={file_id}) arrived. Read it with "
            f"read_file, then call record_analysis with send_id={send.id} and "
            f"file_id={file_id} (echo this exact file_id so the reply attaches to "
            "the right file).",
        ]
    return "\n".join(lines)
