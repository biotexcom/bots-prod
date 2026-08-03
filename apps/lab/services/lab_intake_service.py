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
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal
from uuid import uuid4

import asyncpg
import stamina
import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramServerError,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage, StorageKey
from aiogram.types import ReplyParameters
from structlog.contextvars import bound_contextvars

from apps.lab.config import LabConfig
from apps.lab.features.board.card_dates import card_dates_for
from apps.lab.features.board.card_ops import edit_card_caption, post_card_photo
from apps.lab.features.board.intake_render import file_reply
from apps.lab.features.board.panels import BLOOD_SLOT_ID, UZI_VIDEO_SLOT_ID
from apps.lab.features.board.render import force_uz, jump_url_for
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import FileVerdict, LabEventType
from apps.lab.models.snapshot import FileTrail, finding_entries
from apps.lab.models.snapshot import deviations as snapshot_deviations
from apps.lab.services.intake_queue_poller import RETRY_TRANSIENT_S, retry_seconds
from apps.lab.services.passport_photo_source import PassportPhotoSource
from apps.lab.services.slotting import SlottingInput, apply_slotting, is_complete
from libs.core.timezone import business_today, now_tashkent
from libs.core.uzbek_latin import guard_uzbek_latin
from libs.files.markers import file_marker_line
from libs.flows.observer_proposals import PendingGlanceFile
from libs.flows.topic_turns import TopicKey, TopicLine
from libs.lab_link import CandidateLabSink
from libs.llm.capture.model import DialogMeta, DialogOutcome
from libs.llm.mcp.registry import ToolContext, ToolLadderStage
from libs.models.enums import FileCategory, FileSource, Surface
from libs.telegram.download import DOWNLOAD_RETRY_ATTEMPTS, DOWNLOAD_RETRY_TIMEOUT_S
from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error
from libs.topics.topic_service import GENERAL_THREAD_ID
from libs.vision.frames import VideoExtractError
from libs.vision.prefetch import VisionPrefetchService

if TYPE_CHECKING:
    from collections.abc import Callable

    from aiogram import Bot
    from dishka import AsyncContainer
    from redis.asyncio import Redis

    from apps.lab.models.duplicate import ForeignDuplicate
    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot
    from apps.lab.repositories.lab_repo import (
        LabEventRow,
        LabRepository,
        QueueCategory,
    )
    from libs.files.capture import FileCaptureService
    from libs.files.model import FileRecord
    from libs.files.repo import FilesRepository
    from libs.flows.topic_turns import TopicTurnConductor
    from libs.llm.capture.recorder import DialogRecorder
    from libs.llm.engine.claude_pool import LabOperatorPool
    from libs.llm.engine.claude_process_manager import ClaudeProcessManager
    from libs.models.enums import FileKind
    from libs.telegram.group_sender import GroupSender
    from libs.templates.claude_banners import ClassifiedError

logger = structlog.get_logger(__name__)

# The F2-62 recreate path's "degrade, never fail" set — transient-complete per
# error-handling.md §5 (the doctor twin's `_DEGRADE_ERRORS` mirror).
_RECREATE_DEGRADE = (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramServerError,
)

# ACCEPTED_STALE: legacy-read only (fix-1 D4) — kept so pre-existing LAB dev
# trails still count as accepted; NO writer emits it (drift-locked).
_ACCEPT_VERDICTS = (FileVerdict.ACCEPTED, FileVerdict.ACCEPTED_STALE)
# Row 27 glance fork: these labels take the paid ANALYSIS arm (the operator reads
# the form / video). UNCLASSIFIED is the fail-safe default (dev without Vertex, a
# classifier error, a hash miss) — a missing label costs one vision read, never a
# lost file. Every OTHER label (selfie/receipt/passport/…) takes the dialog arm.
_ANALYSIS_ARM = frozenset(
    {
        FileCategory.ANALYSIS_FORM,
        FileCategory.ULTRASOUND_VIDEO,
        FileCategory.UNCLASSIFIED,
        # F2-51: a УЗИ protocol classified «conclusion» by the glance is a
        # FORM for a slot — same as blood/urine — never the observer's job.
        FileCategory.CONCLUSION,
    }
)
_ERR_THROTTLE_TTL = 3600  # one error-topic line per category per hour (design §4)
# fix-2 §4.11б J1: an attempt-0 row is born 'processing' and due this many seconds
# out — the poller reclaims it ONLY if the in-flight run crashed (never reruns a
# live one). A clean run marks it done long before the deadline.
PROCESSING_DEADLINE_S = 900
# fix-2 §4.11а: a transient network blip on get_file/download is retried inline a
# few times (native stamina backoff+jitter) before the file is parked. The values
# live in `libs.telegram.download` — the ONE download-retry home (the 2026-07-30
# `### dry` row). This module keeps its OWN `_download` body on purpose: it
# branches on the local Bot API server, where a video comes back as an on-disk
# path rather than bytes, and that branch belongs to the consumer, not to the
# shared helper.


@dataclass(frozen=True, slots=True)
class RepaintOutcome:
    """The result of a poller repaint (H1): whether the card was repainted from
    the trail, and any error the re-attempted completeness check reported."""

    repainted: bool
    final_check_error: str | None = None
    # f8c row 24: the outcome reply the repaint POSTED (NULL reply_message_id
    # rows), so the poller can persist it against the queue row. None when the
    # outcome was already posted (reply_message_id set) or nothing was repainted.
    posted_message_id: int | None = None


@dataclass(frozen=True, slots=True)
class _FileCtx:
    """The per-file coordinates threaded through the intake orchestration —
    bundled so the reuse / glance-fork helpers stay below the argument cap."""

    send_id: int
    file_id: str
    file_kind: FileKind
    group_id: int
    thread_id: int
    operator_id: int
    source_message_id: int | None
    queue_id: int | None
    queue_row_id: int | None


class LabIntakeService:
    __slots__ = (
        "_bot",
        "_capture",
        "_conductor",
        "_container",
        "_files",
        "_operator",
        "_operator_pool",
        "_prefetcher",
        "_recorder",
        "_redis",
        "_registry",
        "_repo",
        "_sender",
        "_sink",
        "_storage",
    )

    def __init__(  # noqa: PLR0913
        self,
        *,
        repo: LabRepository,
        operator: ClaudeProcessManager,
        bot: Bot,
        redis: Redis,
        container: AsyncContainer,
        storage: BaseStorage,
        capture: FileCaptureService,
        sender: GroupSender,
        files: FilesRepository,
        operator_pool: LabOperatorPool,
        sink: CandidateLabSink | None = None,
        registry: dict[int, LabConfig] | None = None,
        recorder: DialogRecorder | None = None,
        conductor: TopicTurnConductor | None = None,
        prefetcher: VisionPrefetchService | None = None,
    ) -> None:
        self._repo = repo
        self._operator = operator
        # ф2 capture: opens a per-file lab_operator dialog in _run_operator
        # (Task 10). None → capture off (tests that build the service directly).
        self._recorder = recorder
        self._bot = bot
        self._redis = redis
        self._container = container  # engine tool_context only — never .get() here
        self._storage = storage
        self._capture = capture
        self._sender = sender
        # fix-2 §4.11а: probe an existing files row to keep capture idempotent.
        self._files = files
        # fix-2 §4.11А stage 2: only paint ⏳ when the operator pool is contended.
        self._operator_pool = operator_pool
        self._sink = sink
        # 1d §9А(в): lab_source = the registry lab name (CODE-supplied).
        self._registry = registry or {}
        # Row 27 glance fork: the per-topic conductor a non-analysis file's marker
        # line is submitted to. None → the fork is off (legacy) and every file
        # takes the analysis arm (a WARNING flags the missing wiring).
        self._conductor = conductor
        # lab-one §4.11: the lab is the SECOND prefetch surface. None → no
        # prefetch and the matcher reads live (the shipped fallback), which is
        # what every unit test that builds this service directly gets.
        self._prefetcher = prefetcher

    async def record(
        self,
        *,
        send_id: int,
        inp: SlottingInput,
        operator_id: int,
        file_kind: str | None = None,
        dialog_id: int | None = None,
        # ф3 §4.5: a tool-layer-validated «группа крови» value (None when the
        # operator was unsure) — fires the blood hook when it closes the blood slot.
        blood_type: str | None = None,
    ) -> dict[str, Any]:
        """The tool's write path (CODE authority): atomically read the snapshot
        under the row lock → apply_slotting → persist (analysis_slotted per filled
        slot, else analysis_rejected). The read-modify-write runs inside one locked
        transaction so concurrent file drops on the same send never lose a fill."""
        captured: dict[str, FileVerdict] = {}
        send = await self._repo.get(send_id)
        cfg = self._registry.get(send.lab_id) if send is not None else None
        if cfg is not None:
            # §9А(в): lab_source is CODE-supplied — never a model arg. Overwrite
            # UNCONDITIONALLY, like duplicate_of below: an `is None` guard would
            # let a future caller pre-set the field and have record() trust it.
            inp = dataclasses.replace(inp, lab_source=cfg.name)

        # §4.3: duplicate_of is CODE authority — always OVERWRITE (never
        # `if foreign is not None`), so a caller-supplied value can neither
        # forge a rejection nor survive a guard skip. The DB lookup is the
        # only writer of this field.
        foreign = await self._foreign_duplicate(send, inp.file_id)
        inp = dataclasses.replace(inp, duplicate_of=foreign)

        # §4.23-H item 8: the brain slips a Cyrillic character into its Uzbek
        # line ≈1/3 of runs and no prompt wording stops it — the Latin-script
        # guarantee is CODE's. Every stored/rendered line passes through here,
        # on EVERY verdict: a rejected file keeps a trail row too, and the board
        # renders its description just the same.
        clean = guard_uzbek_latin(
            inp.seen_description, send_id=send_id, file_id=inp.file_id
        )
        if clean != inp.seen_description:
            inp = dataclasses.replace(inp, seen_description=clean)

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
                            "dialog_id": dialog_id,  # ф2 two-way link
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
                payload: dict[str, Any] = {
                    "dialog_id": dialog_id,  # ф2 two-way link
                    "file_id": inp.file_id,
                    "verdict": verdict.value,
                }
                if inp.duplicate_of is not None:
                    payload["duplicate_of_contact_id"] = inp.duplicate_of.contact_id
                events = [(LabEventType.ANALYSIS_REJECTED, payload, operator_id)]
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
        # ф3 §4.5 blood-group hook (post-commit, best-effort): a confidently-read
        # «группа крови» that closed the blood slot THIS call overwrites the card's
        # group. Deterministic: the value was enum-validated in the tool layer.
        blood_filled_now = any(
            slot.panel_item == BLOOD_SLOT_ID
            and slot.filled
            and slot.file_id == inp.file_id
            for slot in new_snap.slots
        )
        if verdict in _ACCEPT_VERDICTS and blood_type is not None and blood_filled_now:
            await self._report_blood(send_id, blood_type, inp.file_id)
        if verdict in _ACCEPT_VERDICTS:
            await self._report_accepted(send_id, new_snap, inp.file_id)
        return {
            "verdict": verdict.value,
            "filled": filled,
            "total": len(new_snap.slots),
        }

    async def _report_accepted(
        self, send_id: int, snap: LabSnapshot, file_id: str
    ) -> None:
        """primary-and-transition §4.1: report the accepted analysis to the
        girl's history AFTER the record transaction committed (the
        `_report_blood` contract). Fired on EVERY accepted file — the sink keeps
        one row per send, so a lost first write self-heals on the next accept
        (grill G1). An INFRA failure is logged loud and swallowed: the lab UI is
        never broken by the potential side; a BUG propagates."""
        if self._sink is None:
            return
        panel_item = next(
            (s.panel_item for s in snap.slots if s.filled and s.file_id == file_id),
            None,
        )
        if panel_item is None:
            return  # an accepted file that filled no slot has no boundary to report
        try:
            send = await self._repo.get(send_id)
            if send is None or send.contact_id is None:
                return  # pre-1c send — no linked girl to report to
            await self._sink.analysis_accepted(
                contact_id=send.contact_id,
                send_id=send_id,
                panel_item=panel_item,
                accepted_on=business_today(),
            )
            logger.info(
                "lab_analysis_accepted_reported",
                send_id=send_id,
                contact_id=send.contact_id,
                panel_item=panel_item,
            )
        except (
            asyncpg.PostgresError,
            asyncpg.InterfaceError,
            ConnectionError,
            TimeoutError,
        ):
            logger.exception("lab_accepted_sink_failed", send_id=send_id)

    async def _report_blood(self, send_id: int, value: str, file_id: str) -> None:
        """Sink call AFTER the record transaction committed: overwrite the card's
        blood group + write the `blood_type_verified` audit event. Mirrors
        `_report_collected` — an INFRA failure is logged + swallowed (the lab UI is
        never broken); a BUG propagates."""
        if self._sink is None:
            return
        try:
            send = await self._repo.get(send_id)
            if send is None or send.contact_id is None:
                return  # pre-1c send — no linked girl to report to
            await self._sink.blood_type_verified(
                contact_id=send.contact_id, value=value, file_id=file_id
            )
            logger.info(
                "lab_blood_type_verified",
                send_id=send_id,
                contact_id=send.contact_id,
            )
        except (
            asyncpg.PostgresError,
            asyncpg.InterfaceError,
            ConnectionError,
            TimeoutError,
        ):
            logger.exception("lab_blood_sink_failed", send_id=send_id)
            return

    async def mark_collected(
        self,
        send_id: int,
        *,
        operator_id: int,
        dialog_id: int | None = None,
        composed_ru: str | None = None,
        composed_uz: str | None = None,
    ) -> dict[str, Any]:
        """The final AI «collected» approval: verify completeness, write the
        `collected` event + flip the snapshot flag (idempotent). The check + flip run
        under the row lock so a concurrent record_analysis cannot race the gate.

        fix-1 F2-59: when EVERY result is normal (no deviations, no ultrasound
        findings) the manager's card would otherwise carry nothing human, so
        the operator's live 1-2 sentence summary is REQUIRED — refused with
        `composed_summary_required` (no event written) until it rides along."""
        if composed_uz:
            composed_uz = guard_uzbek_latin(
                composed_uz, field="composed_uz", send_id=send_id
            )
        result: dict[str, Any] = {}
        # Kept OUTSIDE `result` — the tool relays `result` verbatim, a snapshot
        # object leaking into it would break the tool's JSON serialization.
        captured: list[LabSnapshot] = []

        def mutate(snapshot: LabSnapshot) -> tuple[LabSnapshot, list[LabEventRow]]:
            if not is_complete(snapshot):
                result.update(ok=False, reason="not_all_slots_filled")
                captured.append(snapshot)
                return snapshot, []
            if snapshot.collected:
                result.update(ok=True, reason="already_collected")
                captured.append(snapshot)
                return snapshot, []
            if (
                not snapshot_deviations(snapshot)
                and not finding_entries(snapshot)
                and not (composed_ru and composed_uz)
            ):
                # F2-59 belt: an all-normal panel needs the live summary BEFORE
                # anything is flipped or written.
                result.update(ok=False, reason="composed_summary_required")
                captured.append(snapshot)
                return snapshot, []
            new_snap = snapshot.model_copy(
                update={
                    "collected": True,
                    "collected_by": operator_id,
                    "collected_at": now_tashkent(),
                }
            )
            result.update(ok=True)
            captured.append(new_snap)
            return new_snap, [
                (
                    LabEventType.COLLECTED,
                    {
                        "dialog_id": dialog_id,
                        "composed_ru": composed_ru,
                        "composed_uz": composed_uz,
                    },
                    operator_id,
                )
            ]

        await self._repo.apply_to_snapshot(send_id, mutate)
        snap = captured[-1]
        # Report when collected AND not yet reported — covers a fresh collect AND
        # the H2 replay (an already_collected send whose earlier sink write failed).
        if result.get("ok") and not snap.collected_reported:
            if "reason" not in result:
                logger.info("lab_collected", send_id=send_id)
            await self._report_collected(
                send_id, snap, composed_ru=composed_ru, composed_uz=composed_uz
            )
        return result

    async def _report_collected(
        self,
        send_id: int,
        snap: LabSnapshot,
        *,
        composed_ru: str | None = None,
        composed_uz: str | None = None,
    ) -> None:
        """Sink call AFTER the collected transaction committed (§D-4.1): the girl's
        card flips 🟢 with the deviations block. An INFRA failure is logged +
        swallowed (the `collected_reported` flag stays False → replayed on the next
        mark_collected); a BUG (KeyError in the deviations build) PROPAGATES (H2)."""
        if self._sink is None:
            return
        try:
            send = await self._repo.get(send_id)
            if send is None or send.contact_id is None:
                return  # pre-1c send — no linked girl to report to
            numeric: list[dict[str, object]] = [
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
            ]
            # ф3 §4.4: УЗИ findings ride the SAME deviations list, each stamped
            # kind="finding" (the potential parser defaults numerics to "numeric").
            await self._sink.analyses_collected(
                contact_id=send.contact_id,
                send_id=send_id,
                collected_on=business_today(),
                deviations=[*numeric, *finding_entries(snap)],
                composed_ru=composed_ru,
                composed_uz=composed_uz,
            )
        except (
            asyncpg.PostgresError,
            asyncpg.InterfaceError,
            ConnectionError,
            TimeoutError,
        ):
            # Infra hiccup — the flag stays False, so the next mark_collected
            # replays this report (H2). A BUG is NOT caught here → it propagates.
            logger.exception("lab_sink_write_failed", send_id=send_id)
            return

        # Success: persist the flag (+ audit event) so a re-collect never double-
        # reports. Post-commit of the sink call, mirrors the §D-4.1 ordering.
        def _flag(s: LabSnapshot) -> tuple[LabSnapshot, list[LabEventRow]]:
            return (
                s.model_copy(update={"collected_reported": True}),
                [(LabEventType.COLLECTED_REPORTED, {}, None)],
            )

        await self._repo.apply_to_snapshot(send_id, _flag)

    # ------------------------------------------------------------------ #
    # Orchestration (fire-and-forget per file).                          #
    # ------------------------------------------------------------------ #
    async def journal_drop(
        self,
        *,
        send_id: int,
        file_id: str,
        file_kind: FileKind,
        thread_id: int,
        source_message_id: int | None = None,
    ) -> int:
        """Journal a file AT ARRIVAL (owner 2026-07-08, restart-loss fix): the
        burst collector buffers drops in memory for the quiet window, so the
        queue row must exist BEFORE the buffering — a restart mid-window then
        loses nothing (the poller reclaims the row at its crash deadline).
        Born 'processing' exactly like intake_file's own journal write.
        `source_message_id` (the file's tg message id) is persisted so the poller
        can anchor the outcome reply after a restart (f8c row 24)."""
        queue_id = await self._repo.enqueue(
            send_id=send_id,
            file_id=file_id,
            file_kind=file_kind,
            thread_id=thread_id,
            category="transient",
            next_attempt_at=now_tashkent() + timedelta(seconds=PROCESSING_DEADLINE_S),
            status="processing",
            source_message_id=source_message_id,
        )
        # lab-one §4.1: a file landing in her topic is the room being alive —
        # it resets the 5h quiet clock the sweep computes.
        await self._repo.touch_activity(send_id)
        logger.info("lab_intake_journaled", queue_id=queue_id, file_id=file_id)
        return queue_id

    async def claim_buffered(self, queue_id: int) -> bool:
        """Flush-side CAS on a drop journaled by `journal_drop`: re-arm the crash
        deadline and confirm the poller has not reclaimed the row meanwhile (a
        pack buffered/processed longer than the deadline). False → the poller
        owns the file now; the flush must skip it — never two runs of one file."""
        return await self._repo.refresh_processing_deadline(
            queue_id,
            next_attempt_at=now_tashkent() + timedelta(seconds=PROCESSING_DEADLINE_S),
        )

    async def intake_file(  # noqa: PLR0913
        self,
        *,
        send_id: int,
        file_id: str,
        file_kind: FileKind,
        group_id: int,
        thread_id: int,
        operator_id: int,
        mime: str = "application/octet-stream",
        source_message_id: int | None = None,
        attempt: int = 0,
        queue_row_id: int | None = None,
    ) -> bool:
        """Journal-first-of-all → download → capture → operator run → ONE posted
        outcome reply → card sync → completeness check. Returns True when the file
        needs no retry (slotted or a terminal rejection — a `FileTrail` entry
        exists) and False when it was parked. NEVER raises into the supervising
        caller: the journal row is born FIRST (fix-2 §4.11б), so EVERY later
        failure — now including the download — leaves a claimable row; the file is
        never lost. Failures stay SILENT in-topic (f8c row 24 / clarify 5) but page
        the error topic; only the single outcome reply (or the download-retrying
        notice at attempt 0) is posted, anchored on the file message. On a poller
        re-run (`attempt > 0`) the poller owns the row.

        The steps below are each a private helper (`_ensure_journaled` /
        `_download_with_retries` / `_capture_or_classify` / `_try_shortcut` /
        `_finalize_recorded` / `_finalize_no_trail`) purely to keep this method
        readable — the control flow, every log event and every branch decision
        is unchanged from the single-function version."""
        force_uz()
        scratch = _scratch_path(file_id)
        local_file: Path | None = None
        queue_id: int | None = None
        with bound_contextvars(flow_run_id=str(uuid4()), lab_send_id=send_id):
            logger.info("lab_intake_started", file_kind=file_kind, attempt=attempt)
            try:
                # 1. JOURNAL FIRST OF ALL (fix-2 §4.11б): the row exists before the
                # download — only Postgres can fail before it (and if it is down the
                # whole bot is down).
                queue_id = await self._ensure_journaled(
                    attempt=attempt,
                    queue_row_id=queue_row_id,
                    send_id=send_id,
                    file_id=file_id,
                    file_kind=file_kind,
                    thread_id=thread_id,
                    source_message_id=source_message_id,
                )
                # 2. DOWNLOAD inside a stamina mini-retry — the collector no longer
                # anchors anything (f8c row 24): the single outcome reply is posted
                # only when processing completes. A transient blip resolves inline;
                # a hard failure posts the retrying notice (attempt 0) + re-dues.
                try:
                    capture_path, local_file = await self._download_with_retries(
                        file_id, file_kind, scratch
                    )
                except (TelegramNetworkError, VideoExtractError) as exc:
                    await self._on_download_failure(
                        group_id,
                        thread_id,
                        queue_id,
                        source_message_id=source_message_id,
                        error=str(exc),
                    )
                    return False
                # 3/4a. CAPTURE + GLANCE (fix-2 §4.11а B2 + row 27): idempotent
                # probe — reuse an existing files row's label, else total-capture +
                # AWAITED classify. See `_capture_or_classify`.
                category, record = await self._capture_or_classify(
                    send_id=send_id,
                    file_id=file_id,
                    capture_path=capture_path,
                    operator_id=operator_id,
                    mime=mime,
                )
                ctx = _FileCtx(
                    send_id=send_id,
                    file_id=file_id,
                    file_kind=file_kind,
                    group_id=group_id,
                    thread_id=thread_id,
                    operator_id=operator_id,
                    source_message_id=source_message_id,
                    queue_id=queue_id,
                    queue_row_id=queue_row_id,
                )
                # 4b/4c. Row 27 GLANCE FORK + row 26 KNOWN-FILE REUSE: both skip
                # the paid operator entirely when they fire. See `_try_shortcut`
                # for the exact fallthrough (no conductor wired still tries reuse).
                shortcut = await self._try_shortcut(ctx, category, record)
                if shortcut is not None:
                    return shortcut
                # 5. OPERATOR run — on_stage=None (the ⏳→👀→🧾 ladder is gone,
                # f8c row 24); the seam stays for future consumers (clarify 19).
                error_text = await self._run_operator(
                    send_id,
                    file_kind,
                    operator_id,
                    file_id=file_id,
                    on_stage=None,
                )
                snapshot = await self._repo.read_snapshot(send_id)
                trail = _last_trail(snapshot, file_id)
                if trail is not None:
                    # Recorded — even if a non-terminal error event was seen, the
                    # file IS slotted, so this is a success, not a queue.
                    return await self._finalize_recorded(ctx, trail, snapshot)
                if error_text:
                    # Real engine failure — park (re-due) the journal row + page the
                    # error topic. SILENT in-topic (f8c clarify 5): no queued line.
                    await self._on_failure(
                        send_id,
                        file_id,
                        error_text,
                        queue_id=queue_id,
                    )
                    logger.info("lab_intake_completed", outcome="queued")
                    return False
                # Clean turn, nothing recorded: the operator handled it as a dialog
                # (or a brain gap) — POST the last-resort reply, NO paid re-run (#12E).
                return await self._finalize_no_trail(ctx)
            except Exception:
                # Last resort: an unexpected infra error or bug must never lose the
                # file. Log the traceback (→ error topic) + re-due the journal row (if
                # one exists) — SILENT in-topic (f8c clarify 5). The poller retries +
                # dead-letters. With no journal row (queue_id is None — a failure
                # before the enqueue) there is nothing for the poller to claim; capture
                # may already have archived a blob, which the 1d orphan-GCS job
                # reconciles — the error-topic traceback is the record (Change B/D).
                logger.exception("lab_intake_unexpected", attempt=attempt)
                await self._park_unexpected(queue_id=queue_id)
                return False
            finally:
                _best_effort_unlink(scratch)
                if local_file is not None:
                    # The shared-volume copy the local Bot API server wrote (video,
                    # photo, or PDF), owned by the bot-api uid (matched to the app
                    # uid in compose). Best-effort delete: getFile re-downloads on a
                    # poller retry; lab_orphan_sweep is the safety net for orphans a
                    # crash leaves behind.
                    _best_effort_unlink(local_file)

    async def _ensure_journaled(
        self,
        *,
        attempt: int,
        queue_row_id: int | None,
        send_id: int,
        file_id: str,
        file_kind: FileKind,
        thread_id: int,
        source_message_id: int | None,
    ) -> int | None:
        """intake_file step 1: the burst collector journals every drop AT ARRIVAL
        (`journal_drop`) and hands the row in as `queue_row_id`, so a restart
        during the quiet window loses nothing. Born 'processing', due at the
        crash deadline; a clean run marks it done long before then. `attempt > 0`
        → the poller already owns the row, so no INSERT here (returns None,
        matching the untouched `queue_id` the caller had before this step)."""
        if attempt != 0:
            return None
        if queue_row_id is not None:
            return queue_row_id  # journaled at drop time by the burst collector
        queue_id = await self._repo.enqueue(
            send_id=send_id,
            file_id=file_id,
            file_kind=file_kind,
            thread_id=thread_id,
            category="transient",
            next_attempt_at=now_tashkent() + timedelta(seconds=PROCESSING_DEADLINE_S),
            status="processing",
            source_message_id=source_message_id,
        )
        logger.info("lab_intake_journaled", queue_id=queue_id)
        return queue_id

    async def _download_with_retries(
        self, file_id: str, file_kind: FileKind, scratch: Path
    ) -> tuple[Path, Path | None]:
        """intake_file step 2: `_download` wrapped in a stamina mini-retry on a
        transient `TelegramNetworkError` (`VideoExtractError` is NOT retried — it
        propagates straight to the caller, same as before this extraction)."""
        capture_path, local_file = scratch, None
        async for attempt_ctx in stamina.retry_context(
            on=TelegramNetworkError,
            attempts=DOWNLOAD_RETRY_ATTEMPTS,
            timeout=DOWNLOAD_RETRY_TIMEOUT_S,
        ):
            with attempt_ctx:
                capture_path, local_file = await self._download(
                    file_id, file_kind, scratch
                )
        return capture_path, local_file

    async def _capture_or_classify(
        self,
        *,
        send_id: int,
        file_id: str,
        capture_path: Path,
        operator_id: int,
        mime: str,
    ) -> tuple[FileCategory, FileRecord | None]:
        """intake_file step 3/4a: an idempotent probe — a files row for this
        telegram file_id already exists → reuse its label (no re-capture); else
        total-capture + AWAITED classify. The PROBE, not the attempt counter,
        decides — a re-run whose attempt-0 died before capture still archives;
        one after a good capture never duplicates."""
        existing = await self._files.by_telegram_file_id(file_id)
        if existing is not None:
            logger.info(
                "lab_intake_capture_skipped", has_gs_uri=existing.gs_uri is not None
            )
            return existing.category, existing
        # fix-2b §4.3 attribution: total-capture rows carry the send's girl (one
        # PK fetch; None for a pre-1c send).
        send_row = await self._repo.get(send_id)
        captured = await self._capture.capture_and_classify(
            local_path=capture_path,
            file_id=file_id,
            source=FileSource.LAB,
            contact_id=(send_row.contact_id if send_row is not None else None),
            created_by=operator_id,
            mime=mime,
        )
        # re-read the FULL row (content_hash for the row-26 probe — the capture
        # returns only ref/id/category)
        record = await self._files.by_telegram_file_id(file_id)
        # lab-one §4.11: the eye starts reading the moment the file LANDS, not
        # when the matcher asks — a NEW capture only (a reused row was already
        # read on the turn that captured it). The prefetch is speculative: if it
        # crashes or is missed the matcher falls back to a live read.
        if self._prefetcher is not None:
            self._prefetcher.start(
                file_id=file_id,
                mime=mime,
                telegram_id=operator_id,
                contact_id=(send_row.contact_id if send_row is not None else None),
                surface=Surface.LAB_OPERATOR,
            )
        return captured.category, record

    async def _try_shortcut(
        self, ctx: _FileCtx, category: FileCategory, record: FileRecord | None
    ) -> bool | None:
        """intake_file steps 4b/4c — the two shortcuts that skip the paid
        operator entirely, tried in order. Returns intake_file's final bool the
        instant one fires, else None to fall through to the operator run.

        4b GLANCE FORK (row 27): a non-analysis file (selfie/receipt/…) never
        touches the paid operator — it lands as a marker line in the observer's
        topic. No conductor wired → analysis arm + a WARNING, THEN still falls
        through to 4c (unchanged from before this extraction).

        4c KNOWN-FILE REUSE (row 26) — analysis arm only: the girl re-sent
        byte-identical bytes she already sent (same content_hash from the
        captured row) → copy the stored outcome, no paid vision. Foreign bytes
        never match HER trail, so they fall through to the operator path where
        the foreign-duplicate guard fires as today."""
        if category not in _ANALYSIS_ARM:
            if self._conductor is not None:
                return await self._fork_non_analysis(
                    ctx,
                    category=category,
                    record_id=record.id if record is not None else None,
                )
            logger.warning(
                "lab_glance_no_conductor",
                file_id=ctx.file_id,
                category=category.value,
            )
        content_hash = record.content_hash if record is not None else None
        if content_hash is not None:
            reuse = await self._find_reusable_trail(
                await self._repo.read_snapshot(ctx.send_id), content_hash
            )
            if reuse is not None:
                return await self._reuse_known_file(ctx, reuse)
        return None

    async def _finalize_recorded(
        self, ctx: _FileCtx, trail: FileTrail, snapshot: LabSnapshot
    ) -> bool:
        """intake_file success path: the operator run left a `FileTrail` entry —
        POST the single outcome reply anchored on the file, persist its id (the
        poller's idempotency marker), sync both cards, then the completeness
        check. Returns True when the file needs no retry."""
        outcome_row = ctx.queue_id if ctx.queue_id is not None else ctx.queue_row_id
        try:
            mid = await self._post_outcome_reply(
                ctx.group_id,
                ctx.thread_id,
                file_reply(
                    trail.verdict, trail.seen_description, trail.duplicate_of_name
                ),
                source_message_id=ctx.source_message_id,
            )
            if outcome_row is not None:
                await self._repo.set_queue_reply(outcome_row, mid)
            logger.info(
                "lab_intake_outcome_posted",
                file_id=ctx.file_id,
                verdict=trail.verdict.value,
                message_id=mid,
            )
            await self._sync_card(ctx.send_id, ctx.group_id, snapshot)
        except Exception:
            # A recorded file is NEVER parked (#11): a POST/render failure is
            # loud, not queued — and it must not skip the completeness check +
            # mark_done below (the last file still needs them).
            logger.exception("lab_intake_render_failed")
        # The completeness check re-dues on failure (H1) — never parks the
        # recorded file (#11): re-due only re-attempts the CHECK, it never
        # re-reads the paid file. A RETURNED error and a RAISED one (asyncpg
        # blip, a bug) are treated alike (F3): both set fc_error → re-due
        # (bounded by MAX_ATTEMPTS), so a transient fault on the last file's
        # completeness turn never strands the 🟢 flip. Loud each time.
        fc_error: str | None = None
        try:
            if is_complete(snapshot) and not snapshot.collected:
                fc_error = await self.final_check(
                    ctx.send_id, group_id=ctx.group_id, operator_id=ctx.operator_id
                )
        except Exception as exc:
            logger.exception("lab_intake_final_check_raised")
            fc_error = f"final_check raised: {exc}"
        if fc_error:
            # H1: re-attempt the completeness check. On attempt-0 we own the
            # journal row → re-due it here; on a poller RETRY (queue_id is None,
            # the poller owns the row) we MUST still return False so the poller
            # bumps + re-attempts — otherwise a first-time record whose
            # final_check errors would be marked done and the 🟢 flip + sink
            # report lost forever (code-review #1). The failure already
            # surfaced at ERROR via final_check.
            if ctx.queue_id is not None:
                await self._repo.redue(
                    ctx.queue_id,
                    next_attempt_at=now_tashkent()
                    + timedelta(seconds=retry_seconds("transient")),
                    category="transient",
                )
            logger.info("lab_intake_completed", outcome="final_check_failed")
            return False
        if ctx.queue_id is not None:
            await self._repo.mark_done(ctx.queue_id)
        logger.info("lab_intake_completed", outcome=trail.verdict.value)
        return True

    async def _finalize_no_trail(self, ctx: _FileCtx) -> bool:
        """intake_file's last-resort path: a clean operator turn that recorded
        nothing (handled as a dialog, or a brain gap) — POST the fallback reply,
        NO paid re-run (#12E)."""
        logger.warning("lab_intake_no_trail", file_id=ctx.file_id)
        mid = await self._post_outcome_reply(
            ctx.group_id,
            ctx.thread_id,
            BoardTemplates.could_not_process(),
            source_message_id=ctx.source_message_id,
        )
        outcome_row = ctx.queue_id if ctx.queue_id is not None else ctx.queue_row_id
        if outcome_row is not None:
            await self._repo.set_queue_reply(outcome_row, mid)
        if ctx.queue_id is not None:
            await self._repo.mark_done(ctx.queue_id)
        logger.info("lab_intake_completed", outcome="no_trail_fallback")
        return True

    async def repaint_from_trail(
        self,
        *,
        send_id: int,
        file_id: str,
        group_id: int,
        thread_id: int,
        reply_id: int | None,
        operator_id: int,
    ) -> RepaintOutcome:
        """#12C: a queued row whose file ALREADY has a trail is a RENDER debt, not
        a processing debt — repaint from the trail, never re-run the paid operator.
        Idempotent by construction (f8c clarify 3): a non-NULL `reply_id` means the
        outcome was ALREADY posted → repaint the card only, post nothing. A NULL
        `reply_id` posts the outcome once and returns its id so the poller persists
        it. Returns whether it repainted + any final_check error (H1) + the posted
        message id (None when nothing was posted)."""
        force_uz()
        snapshot = await self._repo.read_snapshot(send_id)
        trail = _last_trail(snapshot, file_id)
        if trail is None:
            return RepaintOutcome(repainted=False)
        fc_error: str | None = None
        posted_message_id: int | None = None
        with bound_contextvars(lab_send_id=send_id):
            if reply_id is None:
                posted_message_id = await self._post_outcome_reply(
                    group_id,
                    thread_id,
                    file_reply(
                        trail.verdict, trail.seen_description, trail.duplicate_of_name
                    ),
                    source_message_id=None,
                )
                logger.info(
                    "lab_intake_outcome_posted",
                    file_id=file_id,
                    verdict=trail.verdict.value,
                    message_id=posted_message_id,
                )
            await self._sync_card(send_id, group_id, snapshot)
            if is_complete(snapshot) and not snapshot.collected:
                fc_error = await self.final_check(
                    send_id, group_id=group_id, operator_id=operator_id
                )
        return RepaintOutcome(
            repainted=True,
            final_check_error=fc_error,
            posted_message_id=posted_message_id,
        )

    async def _find_reusable_trail(
        self, snapshot: LabSnapshot, content_hash: str
    ) -> FileTrail | None:
        """Row 26: the newest trail entry of THIS girl whose bytes she ALREADY
        sent (same content_hash, different telegram id) — a byte-identical re-send.
        Foreign bytes (another girl's file of the same hash) never match her trail,
        so they fall through to the operator path where the foreign-duplicate guard
        fires exactly as today."""
        prior_ids = set(await self._files.telegram_ids_by_hash(content_hash))
        if not prior_ids:
            return None
        for entry in reversed(snapshot.trail):
            if entry.file_id in prior_ids:
                return entry
        return None

    async def _reuse_known_file(self, ctx: _FileCtx, reuse: FileTrail) -> bool:
        """Row 26: answer a byte-identical re-send from the stored outcome — zero
        vision. An accepted original → 🔁 DUPLICATE (its slot stays filled by the
        first file); a rejected original → the SAME rejection line (copied verdict).
        A new trail row is appended for the new telegram id (so a later re-send BY
        THIS id hits `_last_trail` directly), the outcome is posted, the row done."""
        verdict = (
            FileVerdict.DUPLICATE
            if reuse.verdict in _ACCEPT_VERDICTS
            else reuse.verdict
        )

        def mutate(snap: LabSnapshot) -> tuple[LabSnapshot, list[LabEventRow]]:
            entry = FileTrail(
                file_id=ctx.file_id,
                verdict=verdict,
                form_date=reuse.form_date,
                seen_description=reuse.seen_description,
                processed_at=now_tashkent(),
                duplicate_of_contact_id=reuse.duplicate_of_contact_id,
                duplicate_of_name=reuse.duplicate_of_name,
            )
            event: LabEventRow = (
                LabEventType.ANALYSIS_REJECTED,
                {
                    "file_id": ctx.file_id,
                    "verdict": verdict.value,
                    "reused_from_file_id": reuse.file_id,
                },
                ctx.operator_id,
            )
            return snap.model_copy(update={"trail": [*snap.trail, entry]}), [event]

        new_snap = await self._repo.apply_to_snapshot(ctx.send_id, mutate)
        mid = await self._post_outcome_reply(
            ctx.group_id,
            ctx.thread_id,
            file_reply(verdict, reuse.seen_description, reuse.duplicate_of_name),
            source_message_id=ctx.source_message_id,
        )
        outcome_row = ctx.queue_id if ctx.queue_id is not None else ctx.queue_row_id
        if outcome_row is not None:
            await self._repo.set_queue_reply(outcome_row, mid)
        await self._sync_card(ctx.send_id, ctx.group_id, new_snap)
        if ctx.queue_id is not None:
            await self._repo.mark_done(ctx.queue_id)
        logger.info(
            "lab_known_file_reused",
            file_id=ctx.file_id,
            reused_from_file_id=reuse.file_id,
            verdict=verdict.value,
        )
        return True

    async def _fork_non_analysis(
        self, ctx: _FileCtx, *, category: FileCategory, record_id: int | None
    ) -> bool:
        """Row 27: route a non-analysis file to the observer, not the paid operator.
        Its `file_marker_line` is submitted to the conductor as a topic line, its
        (file_id, category) is stashed on the topic FSM for the fate hook (Task 8),
        and the queue row is done — no vision, no per-file reply."""
        assert self._conductor is not None  # gated by the caller
        marker = file_marker_line(record_id, category)
        await self._conductor.submit(
            TopicKey(chat_id=ctx.group_id, thread_id=ctx.thread_id),
            TopicLine(
                message_id=ctx.source_message_id or 0,
                from_id=ctx.operator_id,
                text=marker,
                surface=Surface.LAB_OPERATOR.value,
                ts=now_tashkent().isoformat(),
                file_id=ctx.file_id,
                file_kind=ctx.file_kind,
            ),
        )
        await self._stash_pending_file(
            group_id=ctx.group_id,
            thread_id=ctx.thread_id,
            entry=PendingGlanceFile(
                file_id=ctx.file_id,
                file_kind=ctx.file_kind,
                category=category.value,
                marker=marker,
            ),
        )
        if ctx.queue_id is not None:
            await self._repo.mark_done(ctx.queue_id)
        logger.info(
            "lab_glance_forked",
            send_id=ctx.send_id,
            file_id=ctx.file_id,
            category=category.value,
            files_row_id=record_id,
        )
        return True

    async def _stash_pending_file(
        self, *, group_id: int, thread_id: int | None, entry: PendingGlanceFile
    ) -> None:
        """Append one entry to the topic FSM's `pending_files` list (Redis-backed,
        restart-safe). Built exactly as the lab runner builds its FSMContext so the
        fate hook and the ✅/◀ commit read the same key."""
        state = FSMContext(
            storage=self._storage,
            key=StorageKey(
                bot_id=self._bot.id,
                chat_id=group_id,
                user_id=group_id,
                thread_id=thread_id,
            ),
        )
        data = await state.get_data()
        pending = [*data.get("pending_files", []), entry.dump()]
        await state.update_data(pending_files=pending)

    async def final_check(
        self, send_id: int, *, group_id: int, operator_id: int
    ) -> str | None:
        """The «collected» approval: a second operator turn that may call
        `mark_collected`. On approval the card goes green. Returns None on success or
        the engine error text — routed to the error topic (H1) so a failed
        completeness turn is never silent and the caller can re-due."""
        force_uz()
        error_text = await self._run_operator(send_id, "final_check", operator_id)
        if error_text:
            # H1: surface through the choke point (ERROR → error topic), not a lone
            # warning. The caller re-dues so the poller re-attempts (bounded).
            classified = ClaudeBannerTemplates.classify_error(error_text)
            await self._throttled_error_topic(classified, error_text)
            return error_text
        snapshot = await self._repo.read_snapshot(send_id)
        if snapshot.collected:
            await self._sync_card(send_id, group_id, snapshot)
            logger.info("lab_collected_confirmed", send_id=send_id)
        return None

    # ------------------------------------------------------------------ #
    # Private helpers.                                                    #
    # ------------------------------------------------------------------ #
    async def _send(self, send_id: int) -> LabSend:
        send = await self._repo.get(send_id)
        if send is None:
            msg = f"lab_send {send_id} vanished mid-intake"
            raise ValueError(msg)
        return send

    async def _foreign_duplicate(
        self, send: LabSend | None, file_id: str
    ) -> ForeignDuplicate | None:
        """fix-2b §4.3: is this file byte-identical to one already SLOTTED for
        ANOTHER girl? Read-only; runs BEFORE the locked mutate.

        Two DIFFERENT skips, both LOUD (WARNING) and neither blocking intake:
        `no_contact` — a pre-1c send with no linked girl; normal, nobody to
        compare against. `no_files_row` — capture runs before the operator, so
        an absent row means the file_id never reached `files` (a capture bug, or
        an echoed file_id). Neither pages the error topic — business signal (F4).
        A DB error is NOT caught here: it propagates, so the guard fails CLOSED
        rather than waving a possibly-foreign file through."""
        if send is None or send.contact_id is None:
            logger.warning(
                "lab_duplicate_guard_skipped",
                reason="no_contact",
                file_id=file_id,
            )
            return None
        record = await self._files.by_telegram_file_id(file_id)
        if record is None:
            logger.warning(
                "lab_duplicate_guard_skipped",
                reason="no_files_row",
                file_id=file_id,
            )
            return None
        foreign = await self._repo.foreign_slotted_contact(
            content_hash=record.content_hash,
            exclude_contact_id=send.contact_id,
        )
        if foreign is not None:
            logger.info(
                "lab_duplicate_foreign_detected",
                send_id=send.id,
                contact_id=send.contact_id,
                duplicate_of_contact_id=foreign.contact_id,
                file_id=file_id,
            )
        return foreign

    async def _download(
        self, file_id: str, file_kind: FileKind, scratch: Path
    ) -> tuple[Path, Path | None]:
        """Fetch the file to a local path. Returns (capture_path, server_copy) —
        server_copy is the shared-volume path `finally` must clean, or None on the
        cloud session. Raises TelegramNetworkError on a transient blip (retried by
        the caller) / VideoExtractError when the local server yields no video path."""
        file = await self._bot.get_file(file_id)
        if file_kind == "video":
            # Local Bot API server: get_file returns an absolute on-disk path on the
            # shared volume; the bytes never stream through us. Gemini reads gs://
            # natively — the raw clip is captured, no montage here.
            if not file.file_path:
                raise VideoExtractError("get_file returned no file_path")
            local = Path(file.file_path)
            return local, local
        server_copy: Path | None = None
        if file.file_path and Path(file.file_path).is_absolute():
            # Local Bot API server wrote the file to the shared volume already.
            server_copy = Path(file.file_path)
        await self._bot.download(file, destination=str(scratch))
        return scratch, server_copy

    async def _on_download_failure(
        self,
        group_id: int,
        thread_id: int,
        queue_id: int | None,
        *,
        source_message_id: int | None,
        error: str,
    ) -> None:
        """A download that exhausted its inline retries. On attempt 0 (queue_id set)
        POST the «retrying» notice once (f8c clarify 4) and re-due the journal row so
        the poller picks it up. On a poller re-run queue_id is None → stay SILENT and
        let the returned False bump/dead-letter the row."""
        if queue_id is not None:
            await self._post_outcome_reply(
                group_id,
                thread_id,
                BoardTemplates.download_retrying(),
                source_message_id=source_message_id,
            )
            await self._repo.redue(
                queue_id,
                next_attempt_at=now_tashkent()
                + timedelta(seconds=retry_seconds("transient")),
                category="transient",
            )
        logger.warning("lab_intake_download_failed", error=error)

    async def _post_outcome_reply(
        self,
        group_id: int,
        thread_id: int,
        text: str,
        *,
        source_message_id: int | None,
    ) -> int:
        """Post the file's single outcome/notice reply (f8c row 24): a native reply
        to the FILE message when its id is known, else a plain post into the thread
        (legacy NULL rows — accepted degrade, clarify 2). Returns the posted id."""
        reply_parameters = (
            ReplyParameters(
                message_id=source_message_id, allow_sending_without_reply=True
            )
            if source_message_id is not None
            else None
        )
        msg = await self._sender.send_message(
            chat_id=group_id,
            message_thread_id=thread_id,
            text=text,
            # F2-50: the status line now carries <b> — every caller's free
            # field (file_reply's seen_description/duplicate_of_name) is
            # escaped at its own boundary; the 4 fixed literal callers
            # (could_not_process/download_retrying/dead_letter_line/
            # queued_line) carry no HTML-special characters (verified).
            parse_mode="HTML",
            reply_parameters=reply_parameters,
        )
        return msg.message_id

    async def post_notice(
        self,
        group_id: int,
        thread_id: int,
        source_message_id: int | None,
        text: str,
    ) -> int:
        """Poller entrypoint: post a one-off notice (the dead-letter line) as a fresh
        reply to the file. Replaces the retired `edit_reply` — the ladder anchor is
        gone (f8c row 24)."""
        return await self._post_outcome_reply(
            group_id, thread_id, text, source_message_id=source_message_id
        )

    async def _run_operator(
        self,
        send_id: int,
        file_kind: str,
        operator_id: int,
        *,
        file_id: str | None = None,
        on_stage: Callable[[ToolLadderStage], None] | None = None,
    ) -> str:
        snapshot = await self._repo.read_snapshot(send_id)
        send = await self._send(send_id)
        prompt = _build_prompt(send, snapshot, file_kind, file_id)
        # ф2 capture: a per-file lab_operator dialog, UNREGISTERED (register=False)
        # so it never collides with the composer's topic-keyed dialog on
        # (lab_operator, send_id). The engine injects its id/handle into the ctx
        # signals, so the write tools stamp payload.dialog_id (two-way link).
        handle = None
        if self._recorder is not None:
            # try_open degrades to None on a DB failure — an intake run must not
            # fail because capture could not open its per-file dialog.
            handle = await self._recorder.try_open(
                DialogMeta(
                    surface=Surface.LAB_OPERATOR,
                    party="lab",
                    flow_run_id=str(uuid4()),
                    initiator_id=operator_id,
                    contact_id=send.contact_id,
                    context={
                        "send_id": send_id,
                        "file_kind": file_kind,
                        "file_id": file_id,
                    },
                ),
                register=False,
            )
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
            # The stage hook survives for future consumers; the lab surface passes
            # on_stage=None — the ⏳→👀→🧾 ladder is gone (f8c row 24).
            on_stage=on_stage,
        )
        error_text = ""
        try:
            async with contextlib.aclosing(
                self._operator.send(
                    operator_id,
                    prompt,
                    remember=False,
                    tool_context=ctx,
                    capture=handle,
                )
            ) as stream:
                async for ev in stream:
                    if ev.kind == "error":
                        error_text = ev.text
            if handle is not None:
                handle.close(
                    DialogOutcome.ERROR if error_text else DialogOutcome.ANSWERED
                )
        finally:
            # This per-file handle is UNREGISTERED (register=False), so the engine's
            # automint safety net never covers it and close_for can't reach it — the
            # ONLY closer is above. If the run is cancelled/errors before it (deploy
            # mid-intake, upstream timeout), close CANCELLED here so the dialog never
            # leaks open forever (code-review). close is idempotent → no-op on the
            # happy path.
            if handle is not None and not handle.is_closed:
                handle.close(DialogOutcome.CANCELLED)
        return error_text

    async def _on_failure(
        self,
        send_id: int,
        file_id: str,
        error_text: str,
        *,
        queue_id: int | None,
    ) -> None:
        # SILENT in-topic (f8c clarify 5): re-due + FILE_QUEUED trail event + page the
        # error topic. No queued line is posted anymore.
        classified = ClaudeBannerTemplates.classify_error(error_text)
        category: QueueCategory = (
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

    async def _park_unexpected(self, *, queue_id: int | None) -> None:
        """Best-effort park after an unexpected error: re-due the journal row (so the
        poller retries), suppressed so the handler can never raise again. SILENT
        in-topic (f8c clarify 5) — the error-topic traceback is the record. A failure
        BEFORE the enqueue leaves queue_id None — no journal row for the poller to
        claim, so there is nothing to re-run (a capture that already ran is reconciled
        by the 1d orphan-GCS job)."""
        if queue_id is not None:
            try:
                await self._repo.redue(
                    queue_id,
                    next_attempt_at=now_tashkent()
                    + timedelta(seconds=RETRY_TRANSIENT_S),
                    category="transient",
                )
            except (asyncpg.PostgresError, asyncpg.InterfaceError):
                # A correlated DB outage: the primary fault is already paged; log
                # the failed safety-net re-arm too (never a bare suppress) — the
                # row still self-heals at its old crash deadline.
                logger.exception("lab_intake_park_redue_failed", queue_id=queue_id)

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

    async def _sync_card(
        self, send_id: int, group_id: int, snapshot: LabSnapshot
    ) -> None:
        """Repaint BOTH checklist cards from the snapshot: the pinned topic card
        (expanded) and the board card (in its persisted expand state, F2-54),
        each WITH its keyboard — a caption edit that omits reply_markup would
        strip the buttons."""
        send = await self._send(send_id)
        manager = await self._repo.manager_pseudonym(send_id)
        dates = await card_dates_for(self._repo, send)
        force_uz()
        # A card repaint that fails must NOT be silent (code-review F1): the shared
        # helper suppresses only benign edit errors and logs `lab_card_sync_failed`
        # at WARNING (the distinct analytics key for the intake sync path).
        topic_ok = snapshot.header_message_id is not None and await edit_card_caption(
            self._sender,
            group_id=group_id,
            message_id=snapshot.header_message_id,
            send=send,
            snapshot=snapshot,
            place="topic",
            expanded=True,
            jump_url=None,
            manager=manager,
            dates=dates,
            log_event="lab_card_sync_failed",
        )
        board_ok = send.board_message_id is not None and await edit_card_caption(
            self._sender,
            group_id=group_id,
            message_id=send.board_message_id,
            send=send,
            snapshot=snapshot,
            place="board",
            expanded=snapshot.board_expanded,
            jump_url=jump_url_for(group_id, send),
            manager=manager,
            dates=dates,
            log_event="lab_card_sync_failed",
        )
        # fix-4 F2-62, the lab half the owner asked for: a twin that no longer
        # edits is LOST, not benign. Page it and re-post — the WARNING-only
        # branch was the ledger's own complaint. Only a card that EXISTED and
        # went missing is recreated; a send with no board card yet is the
        # normal pre-surface state and belongs to `ensure_surface`.
        # Each recreate degrades on its OWN (fix-4 post-work, the doctor twin's
        # rule): a failed topic recreate must not skip the board one, and a DB
        # error inside must not blow through the caller.
        recreates: tuple[tuple[Literal["topic", "board"], bool], ...] = (
            ("topic", snapshot.header_message_id is not None and not topic_ok),
            ("board", send.board_message_id is not None and not board_ok),
        )
        for copy, lost in recreates:
            if not lost:
                continue
            try:
                await self._recreate_card(send, group_id, snapshot, manager, copy=copy)
            except (
                *_RECREATE_DEGRADE,
                asyncpg.PostgresError,
                asyncpg.InterfaceError,
            ):
                logger.exception(
                    "lab_card_copy_recreate_failed", send_id=send.id, copy=copy
                )

    async def _recreate_card(
        self,
        send: LabSend,
        group_id: int,
        snapshot: LabSnapshot,
        manager: str | None,
        *,
        copy: Literal["topic", "board"],
    ) -> None:
        """F2-62: re-post a lost twin and rebind it, so the pair converges with
        no manual UPDATE.

        The topic copy mirrors `BoardService.post_topic_anchor` (post → pin →
        persist) and the board copy mirrors `SendService.ensure_surface`'s post
        block. They are re-implemented rather than called: this service is
        APP-scoped and both of those are REQUEST-scoped, so it cannot hold
        them. Keep the three-step shape in sync with those two — a THIRD copy
        of it is the moment to extract a shared helper."""
        is_topic = copy == "topic"
        thread_id = send.topic_thread_id if is_topic else GENERAL_THREAD_ID
        _card_lost(
            send.id,
            copy,
            snapshot.header_message_id if is_topic else send.board_message_id,
        )
        if thread_id is None:
            # The topic itself is gone, not just the card — `open_topic` posts a
            # fresh anchor when the operator next opens it (F2-32 lazy rebuild).
            return
        msg = await post_card_photo(
            self._sender,
            group_id=group_id,
            thread_id=thread_id,
            photo=send.passport_file_id,
            send=send,
            snapshot=snapshot,
            place=copy,
            expanded=is_topic,
            jump_url=None if is_topic else jump_url_for(group_id, send),
            manager=manager,
            # fix-3 §4.4: this service already holds both halves of the photo
            # source, so the re-created twin keeps the photo look too.
            photo_source=PassportPhotoSource(files=self._files, bot=self._bot),
            dates=await card_dates_for(self._repo, send),
        )
        if is_topic:
            # Bind FIRST: a pin failure must not orphan the fresh post — with
            # the id unbound, every later sync would recreate yet another
            # duplicate card instead of reusing this one.
            await self._repo.set_header_message_id(send.id, msg.message_id)
            try:
                await self._sender.pin_chat_message(
                    group_id, msg.message_id, disable_notification=True
                )
            except _RECREATE_DEGRADE:
                logger.exception("lab_card_recreate_pin_failed", send_id=send.id)
        else:
            await self._repo.set_board_message_id(send.id, msg.message_id)
        logger.info(
            "lab_card_copy_recreated",
            send_id=send.id,
            copy=copy,
            message_id=msg.message_id,
        )


def _card_lost(send_id: int, copy: str, message_id: int | None) -> None:
    """The F2-62 page: a twin card vanished. ERROR — nothing else notices, and
    the two copies would silently disagree until someone opened the topic."""
    logger.error(
        "lab_card_copy_lost", send_id=send_id, copy=copy, message_id=message_id
    )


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
        # fix-6 T2b: her program never reaches the lab — the PANEL below is the
        # whole answer; the program only derives it internally (`panels.py`).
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
            "read_file: is this an ultrasound? Then call record_analysis with "
            f"send_id={send.id}, file_id={file_id} (echo this exact id so the "
            f"reply attaches to the video), is_ultrasound=<your judgment>, and "
            f"slots=[{{'panel_item': '{UZI_VIDEO_SLOT_ID}', ...}}] — the video "
            "ALWAYS fills this ONE slot, never a per-zone one (the paper "
            "forms cover the zones separately). If it is NOT an ultrasound, "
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
