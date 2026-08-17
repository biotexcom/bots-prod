"""LabIntakeService — the intake orchestrator (design §1, reuse §2/§5).

`record` / `mark_collected` are the CODE write-paths: they run the pure slotting
authority and persist the snapshot + events. Since lab-one §4.13 they have NO
model caller — the retired `apps/lab/mcp_tools.py` used to reach them, and today
`_match_and_record` and `complete_collection` call them in-process, so every belt
they wear now guards a code path rather than a tool argument.

The service stays APP-scoped (Task 14): `read_file` still resolves shared deps
from `ctx.container` = the APP parent (NEVER the closed REQUEST sub-container —
the MCP1 lesson).
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, cast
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
from apps.lab.features.board.card_sync import CardSyncDeps, sync_card_copies
from apps.lab.features.board.panels import BLOOD_SLOT_ID, panel_items
from apps.lab.features.board.render import OPERATOR_ROOM_LANGUAGE, force_lang
from apps.lab.features.board.templates import (
    BRAIN_WORDED_VERDICTS,
    SILENT_VERDICTS,
    BoardTemplates,
    LabTransportMode,
)
from apps.lab.models.enums import FileVerdict, LabEventType
from apps.lab.models.snapshot import FileTrail, finding_entries
from apps.lab.models.snapshot import deviations as snapshot_deviations
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository
from apps.lab.services.intake_queue_poller import RETRY_TRANSIENT_S, retry_seconds
from apps.lab.services.slot_matcher import (
    Escalation,
    EscalationReason,
    match_perception,
    merge_decision,
    seen_description,
)
from apps.lab.services.slotting import (
    MAX_AGE_DAYS,
    SlotDecision,
    SlottingInput,
    UnresolvedRow,
    apply_slotting,
    is_complete,
)
from libs.core.timezone import business_today, now_tashkent
from libs.core.uzbek_latin import guard_uzbek_latin
from libs.files.markers import file_marker_line
from libs.flows.brain_markers import parse_reply_markers
from libs.flows.observer_proposals import PendingGlanceFile
from libs.flows.topic_turns import TopicKey, TopicLine
from libs.lab_link import CandidateLabSink
from libs.llm.engine.document_reader import (
    DocumentFacts,
    DocumentReaderService,
)
from libs.models.enums import BloodType, FileCategory, FileSource, Surface
from libs.rooms.mirror import BotText, RoomMirror
from libs.rooms.models import RoomLanguage
from libs.telegram.download import (
    DOWNLOAD_RETRY_ATTEMPTS,
    DOWNLOAD_RETRY_TIMEOUT_S,
    DOWNLOAD_TIMEOUT_LONG_S,
)
from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error
from libs.vision.frames import VideoExtractError
from libs.vision.prefetch import VisionPrefetchService
from libs.vision.prompt import perception_prompt_for, perception_schema_for

if TYPE_CHECKING:
    from collections.abc import Sequence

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


def _all_normal(snapshot: LabSnapshot) -> bool:
    """The F2-59 condition, read from ONE place: no deviations and no findings.

    `mark_collected`'s belt refuses an all-normal flip without the composed
    summary — this predicate is what decides whether to go and get one, so the
    two must agree by construction (same two folds, same order)."""
    return not snapshot_deviations(snapshot) and not finding_entries(snapshot)


# lab-one §4.18: Telegram's cloud API stops at 20 MB; the refusal fires a hair
# under it so a file that WOULD fail is refused before the attempt.
CLOUD_FILE_SIZE_LIMIT_BYTES: Final[int] = 19 * 1024 * 1024


class FileTooLargeForCloudError(Exception):
    """This process cannot fetch the file at all on a cloud session (§4.18).

    A `UserError` in spirit — the lab's own fix is «send a smaller file» — so it
    is caught at the intake boundary and answered with one honest line, never
    parked and retried (a retry of the same bytes fails identically)."""


@dataclasses.dataclass(frozen=True, slots=True)
class _MatchOutcome:
    """What step 5 did: forked to the operator, recorded cleanly, or failed.

    Three states the caller must tell apart — a bare `str | None` could not say
    «forked» without overloading the error string."""

    forked: bool = False
    error: str | None = None


# lab-one §4.13: which glance label the marker line carries per escalation. The
# label is what the OPERATOR reads; the machine reason rides beside it, so the
# brain sees both what the file looks like and why code declined.
_ESCALATION_CATEGORY: dict[EscalationReason, FileCategory] = {
    EscalationReason.UNREADABLE: FileCategory.OTHER,
    EscalationReason.UNKNOWN_WHOSE: FileCategory.ANALYSIS_FORM,
    EscalationReason.DISPUTED_MATCH: FileCategory.ANALYSIS_FORM,
    EscalationReason.NON_ANALYSIS: FileCategory.OTHER,
}

# `_ANALYSIS_ARM` lived here until lab-one §4.13. It listed the glance categories
# that took the operator arm — a routing question the matcher now answers from the
# eye's `doc_type` instead, so the set had no reader left. Deleted, not kept "just
# in case": a second routing vocabulary is exactly the mis-route Clarify C5 warns of.
# ф3 §4.3: the real blood groups the hook may persist. UNKNOWN («Не знаю») is
# EXCLUDED — it is an explicit non-answer, and writing it would overwrite a known
# group with ignorance.
_VALID_BLOOD_TYPES: Final[frozenset[str]] = frozenset(
    bt.value for bt in BloodType if bt is not BloodType.UNKNOWN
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
    completion_error: str | None = None
    # f8c row 24: the outcome reply the repaint POSTED (NULL reply_message_id
    # rows), so the poller can persist it against the queue row. None when the
    # outcome was already posted (reply_message_id set) or nothing was repainted.
    posted_message_id: int | None = None


def _apply_row_mappings(
    mappings: list[dict[str, Any]],
    rows: list[UnresolvedRow],
    *,
    panel: dict[str, str],
    decisions: list[SlotDecision],
) -> tuple[list[str], list[str]]:
    """Apply the brain's numbered row answers onto `decisions` IN PLACE.

    Fix 2 (owner 2026-08-09): rows are addressed by NUMBER (a model reliably
    echoes an index, never a byte-exact string — the «[date] tail» ate HbA1c),
    and there is NO silent branch: every listed row either files (a valid panel
    id — same-cell repeats merge quietly, fix 1) or lands in `notes` for the
    room, including rows the brain skipped or answered unusably. Returns
    (newly-added slot ids, notes)."""
    by_index = dict(enumerate(rows, start=1))
    own_slots = {d.panel_item for d in decisions}
    answered: set[int] = set()
    added: list[str] = []
    notes: list[str] = []
    for m in mappings:
        try:
            idx = int(str(m.get("row", "")).strip())
        except ValueError:
            idx = 0
        row = by_index.get(idx)
        if row is None or idx in answered:
            continue
        answered.add(idx)
        slot = m.get("slot")
        if isinstance(slot, str) and slot in panel:
            merge_decision(
                decisions,
                SlotDecision(
                    panel_item=slot,
                    analysis_name=row.name,
                    parameters=row.parameters,
                    conclusion=row.conclusion,
                    has_finding=False,
                ),
            )
            if slot not in own_slots:
                added.append(slot)
            own_slots.add(slot)
        else:
            note = str(m.get("note", "") or "").strip()
            notes.append(f"{row.name}: {note}" if note else row.name)
    for idx, row in by_index.items():
        if idx not in answered:
            notes.append(f"{row.name}: no usable mapping answer")
    return added, notes


def _record_events(
    snapshot: LabSnapshot,
    inp: SlottingInput,
    *,
    verdict: FileVerdict,
    dialog_id: int | None,
    operator_id: int,
    sibling_belt_disarmed: bool,
) -> list[LabEventRow]:
    """The `lab_events` rows one `record()` call writes: one ANALYSIS_SLOTTED per
    slot this file filled, or one ANALYSIS_REJECTED.

    Lifted out of `record`'s `mutate` so that function stays under the C901
    complexity ratchet; the branching is unchanged."""
    payload: dict[str, Any] = {
        "dialog_id": dialog_id,  # ф2 two-way link
        "file_id": inp.file_id,
        "verdict": verdict.value,
    }
    if verdict in _ACCEPT_VERDICTS:
        if sibling_belt_disarmed:
            # §4.6a: the audit mark that a human's WORD, not a birthdate,
            # separated the twins.
            payload["sibling_belt_disarmed"] = True
        # Owner 2026-08-17: the anketa sheet's shape + printed page number —
        # the delivery reads them back to lay the листы in true order.
        if inp.anketa_page_kind:
            payload["page_kind"] = inp.anketa_page_kind
        if inp.anketa_page_no is not None:
            payload["page_no"] = inp.anketa_page_no
        return [
            (
                LabEventType.ANALYSIS_SLOTTED,
                {**payload, "panel_item": slot.panel_item},
                operator_id,
            )
            for slot in snapshot.slots
            if slot.filled and slot.file_id == inp.file_id
        ]
    if inp.duplicate_of is not None:
        payload["duplicate_of_contact_id"] = inp.duplicate_of.contact_id
    if inp.dob_mismatch is not None:
        # The audit record of WHAT was compared — a visible false rejection
        # (~1% of genuinely-hers dated forms) is answered from these two dates,
        # not from a second read.
        payload["printed_dob"] = inp.dob_mismatch.printed.isoformat()
        payload["passport_dob"] = inp.dob_mismatch.passport.isoformat()
    return [(LabEventType.ANALYSIS_REJECTED, payload, operator_id)]


@dataclass(frozen=True, slots=True)
class MixupOutcome:
    """What the worker's answer settled (lab-dob-cross-check §4.6a). `files` is
    empty on «mixed up» — nothing is counted — and on a refused (unmatched)
    line. `mixed_up=False` therefore means BOTH «confirmed no mix-up» AND «the
    answer failed validation» — today only `files` drives behaviour, so a
    future consumer branching on `mixed_up` alone must first split the two
    (Post-work reviewer note)."""

    mixed_up: bool
    files: tuple[tuple[str, FileKind], ...] = ()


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
        "_dialog",
        "_files",
        "_mirror",
        "_operator_pool",
        "_prefetcher",
        "_reader",
        "_recorder",
        "_redis",
        "_registry",
        "_repo",
        "_rooms",
        "_sender",
        "_sink",
        "_storage",
        "_transport",
    )

    def __init__(  # noqa: PLR0913
        self,
        *,
        repo: LabRepository,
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
        rooms: LabRoomsRepository | None = None,
        mirror: RoomMirror | None = None,
        recorder: DialogRecorder | None = None,
        conductor: TopicTurnConductor | None = None,
        prefetcher: VisionPrefetchService | None = None,
        reader: DocumentReaderService | None = None,
        dialog: LabDialogProcessManager | None = None,
        transport: LabTransportMode = LabTransportMode.LOCAL,
    ) -> None:
        self._repo = repo
        # ф2 capture: the dialog recorder (the intake operator it used to
        # open per file is retired — lab-one §4.13).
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
        # T31: where this send's cards live in every room. Absent → the
        # repaint seam falls back to the single pre-rooms pair.
        self._rooms = rooms
        # T38: the bot's own words have to reach BOTH rooms. Absent → they are
        # posted into the operator's room only, which is what every unit test
        # written before the two-rooms concept still expects.
        self._mirror = mirror
        # Row 27 glance fork: the per-topic conductor a non-analysis file's marker
        # line is submitted to. None → the fork is off (legacy) and every file
        # takes the analysis arm (a WARNING flags the missing wiring).
        self._conductor = conductor
        # lab-one §4.11: the lab is the SECOND prefetch surface. None → no
        # prefetch and the matcher reads live (the shipped fallback), which is
        # what every unit test that builds this service directly gets.
        self._prefetcher = prefetcher
        # lab-one §4.13: the live-read fallback when the prefetch missed. None →
        # a miss escalates as unreadable, which is the safe direction.
        self._reader = reader
        # lab-one §4.14: the TOPIC operator — the same brain the girl's room
        # talks to, so the collected summary is composed with its memory hot
        # (D5). None → `complete_collection` reports an error and re-dues.
        self._dialog = dialog
        # lab-one §4.18: how this process fetches files. LOCAL by default —
        # prod and the standard lab dev setup both run the Bot API server, and
        # a wrong LOCAL guess only means the shipped behaviour, while a wrong
        # CLOUD guess would refuse files it could actually fetch.
        self._transport = transport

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
        # lab-dob-cross-check §4.6a: this run followed a human's «no mix-up»
        # answer. Recorded on an ACCEPTED file's event as the audit mark that a
        # WORD, not a birthdate, separated the twins.
        sibling_belt_disarmed: bool = False,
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
            return new_snap, _record_events(
                new_snap,
                inp,
                verdict=verdict,
                dialog_id=dialog_id,
                operator_id=operator_id,
                sibling_belt_disarmed=sibling_belt_disarmed,
            )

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
        if inp.dob_mismatch is not None:
            logger.info(
                "lab_dob_mismatch",
                send_id=send_id,
                file_id=inp.file_id,
                printed=inp.dob_mismatch.printed.isoformat(),
                passport=inp.dob_mismatch.passport.isoformat(),
            )
        # ф3 §4.5 blood-group hook (post-commit, best-effort): a confidently-read
        # «группа крови» that closed the blood slot THIS call overwrites the card's
        # group. The enum wall used to live in the tool layer; lab-one T15b moved
        # it HERE with the caller, because the value now comes off the FORM (the
        # eye transcribes what is printed) and a form can print anything.
        group = _valid_blood_type(blood_type, send_id=send_id)
        blood_filled_now = any(
            slot.panel_item == BLOOD_SLOT_ID
            and slot.filled
            and slot.file_id == inp.file_id
            for slot in new_snap.slots
        )
        if verdict in _ACCEPT_VERDICTS and group is not None and blood_filled_now:
            await self._report_blood(send_id, group, inp.file_id)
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
        under the row lock so a concurrent fill cannot race the gate.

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
            if _all_normal(snapshot) and not (composed_ru and composed_uz):
                # F2-59 belt: an all-normal panel needs the live summary BEFORE
                # anything is flipped or written. Same predicate `_all_normal`
                # gates on in `complete_collection` — sharing it is what makes
                # the two agree BY CONSTRUCTION, not by two hand-kept copies.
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
        if result.get("ok") and "reason" not in result:
            # Fix 9 (live acceptance): «собрано» turns the TOPIC TITLE 🟢 too —
            # until now only the cards flipped and the title stayed 🔵 forever.
            await self._retitle_collected(send_id, snap)
        # Report when collected AND not yet reported — covers a fresh collect AND
        # the H2 replay (an already_collected send whose earlier sink write failed).
        if result.get("ok") and not snap.collected_reported:
            if "reason" not in result:
                logger.info("lab_collected", send_id=send_id)
            await self._report_collected(
                send_id, snap, composed_ru=composed_ru, composed_uz=composed_uz
            )
        return result

    async def _retitle_collected(self, send_id: int, snap: LabSnapshot) -> None:
        """Fix 9: rename her topic 🟢 in every room the moment «собрано» lands —
        the minimal twin of `SendService._rename_topic` (the send service is not
        injectable here; a third copy is the extraction trigger). Best-effort:
        a lost rename is a lost repaint, never a lost collect."""
        from apps.lab.features.board.render import topic_title

        try:
            send = await self._repo.get(send_id)
            if send is None or send.topic_thread_id is None:
                return
            cfg = self._registry.get(send.lab_id)
            if cfg is None:
                return
            surfaces = (
                {s.room_id: s for s in await self._rooms.surfaces_for(send_id)}
                if self._rooms is not None
                else {}
            )
            manager = await self._repo.manager_pseudonym(send_id)
            for room in cfg.rooms_in_order:
                surface = surfaces.get(room.room_id)
                thread_id = (surface.thread_id if surface else None) or (
                    send.topic_thread_id
                    if room.room_id == cfg.primary_room.room_id
                    else None
                )
                if thread_id is None:
                    continue
                force_lang(room.language)
                try:
                    await self._sender.edit_forum_topic(
                        room.group_id,
                        thread_id,
                        name=topic_title(
                            send,
                            passport_name=snap.passport_name,
                            manager=manager,
                            collected=snap.collected,
                        ),
                    )
                except TelegramBadRequest as exc:
                    if "not modified" not in exc.message.lower():
                        raise
        except _RECREATE_DEGRADE as exc:
            logger.warning(
                "lab_collected_retitle_failed", send_id=send_id, error=str(exc)
            )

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
        # it touches `last_activity_at` (the sweep that read it is gone — T43).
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

    async def warm_pack(
        self,
        send_id: int,
        files: Sequence[tuple[str, FileKind, str, int]],
    ) -> None:
        """Fix 4 (owner 2026-08-09): start the EYE for the WHOLE pack at once.

        The flush ladder is strictly sequential (order + integrity), and until
        now each file's download/capture/vision-read started only on its ladder
        turn — so the 10-wide read pool never saw more than one lab file and a
        10-PDF pack took ~30s × 10. This warm pass runs download → capture →
        classify → prefetch-start for every file IN PARALLEL (the read pool
        caps HTTP width); every step is idempotent, so the ladder simply finds
        each file's read already done (or in flight). Speculative by contract:
        any failure here is logged and swallowed — the ladder re-runs the same
        steps itself and stays the single source of outcomes.

        `files` rows are `(file_id, file_kind, mime, operator_id)`."""

        async def _warm_one(
            file_id: str, file_kind: FileKind, mime: str, operator_id: int
        ) -> None:
            try:
                capture_path, _ = await self._download_with_retries(
                    file_id, file_kind, _scratch_path(file_id)
                )
                await self._capture_or_classify(
                    send_id=send_id,
                    file_id=file_id,
                    capture_path=capture_path,
                    operator_id=operator_id,
                    mime=mime,
                )
            except Exception as exc:
                logger.warning(
                    "lab_pack_warm_failed",
                    send_id=send_id,
                    file_id=file_id,
                    error=str(exc),
                )

        logger.info("lab_pack_warm_started", send_id=send_id, files=len(files))
        async with asyncio.TaskGroup() as tg:
            for file_id, file_kind, mime, operator_id in files:
                tg.create_task(_warm_one(file_id, file_kind, mime, operator_id))
        logger.info("lab_pack_warm_completed", send_id=send_id, files=len(files))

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
        disarm_sibling_belt: bool = False,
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
        `_finalize_recorded`) purely to keep this method
        readable — the control flow, every log event and every branch decision
        is unchanged from the single-function version."""
        force_lang(OPERATOR_ROOM_LANGUAGE)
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
                except FileTooLargeForCloudError:
                    # lab-one §4.18: a CERTAIN rejection — one honest line and
                    # the row is DONE. Retrying identical bytes on the same
                    # transport fails identically, so it must not park.
                    logger.warning(
                        "lab_file_too_large_for_cloud",
                        file_id=file_id,
                        send_id=send_id,
                    )
                    await self._post_outcome_reply(
                        group_id,
                        thread_id,
                        BoardTemplates.file_too_large_for_cloud,
                        source_message_id=source_message_id,
                        send_id=send_id,
                    )
                    if queue_id is not None:
                        await self._repo.mark_done(queue_id)
                    return True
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
                # AWAITED classify. See `_capture_or_classify`. The glance label is
                # stored on the `files` row for analytics; §4.13 took it OUT of
                # routing, so intake itself never reads it again.
                _glance_category, record = await self._capture_or_classify(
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
                # 4c. Row 26 KNOWN-FILE REUSE — the one remaining shortcut that
                # skips paid vision entirely. §4.13 retired its sibling glance fork.
                shortcut = await self._try_shortcut(ctx, record)
                if shortcut is not None:
                    return shortcut
                # 5. MATCH (lab-one §4.13): the reading the eye already made at
                # capture, routed by CODE. ZERO Claude turns on a clean file —
                # the ONE conversational operator answers EXCEPTIONS only.
                matched = await self._match_and_record(
                    ctx,
                    mime=mime,
                    record_id=record.id if record is not None else None,
                    disarm_sibling_belt=disarm_sibling_belt,
                )
                if matched.forked:
                    return True
                error_text = matched.error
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
                # lab-one §4.13: unreachable by construction — the matcher either
                # records (a trail exists) or forks (returned above). A trail-less
                # fall-through is a bug, so it PARKS and pages rather than
                # inventing a reply.
                await self._on_failure(
                    send_id,
                    file_id,
                    "matched but no trail was written",
                    queue_id=queue_id,
                )
                return False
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
        self, ctx: _FileCtx, record: FileRecord | None
    ) -> bool | None:
        """intake_file steps 4b/4c — the two shortcuts that skip the paid
        operator entirely, tried in order. Returns intake_file's final bool the
        instant one fires, else None to fall through to the matcher.

        KNOWN-FILE REUSE (row 26): the girl re-sent byte-identical bytes she
        already sent (same content_hash from the captured row) → copy the stored
        outcome, no paid vision. Foreign bytes never match HER trail, so they
        fall through to the matcher, where the foreign-duplicate guard fires as
        today.

        lab-one §4.13 REMOVED the sibling glance fork that used to sit here: it
        routed on the classifier's `FileCategory` while the matcher routes on
        the eye's `doc_type`, and two vocabularies deciding one question is
        exactly the mis-route Clarify C5 warns about. The matcher's NON_ANALYSIS
        escalation owns it now."""
        content_hash = record.content_hash if record is not None else None
        if content_hash is not None:
            reuse = await self._find_reusable_trail(
                await self._repo.read_snapshot(ctx.send_id),
                content_hash,
                send_id=ctx.send_id,
            )
            if reuse is not None:
                return await self._reuse_known_file(ctx, reuse)
        return None

    async def _post_trail_outcome(
        self, trail: FileTrail, *, ctx: _FileCtx
    ) -> int | None:
        """Post a file's single outcome reply, or stay silent. Returns the
        posted message id, or None when nothing was template-posted.

        The silence rule lives HERE and nowhere else (lab-one §4.15, owner
        2026-08-03: «чтобы с одного места»): three call paths used to build the
        reply themselves, so a rule written at the call sites would be the same
        defect in three copies. Each caller only honours a `None` return — none
        of them re-tests the verdict.

        And so does the BRAIN-WORDED rule, for the same reason: a verdict whose
        FACT is code's but whose SENTENCE is Claude's (queue §8) forks the fact
        to the conductor and posts no template line. Unlike the silent set,
        the brain-worded set carries no single-read-site drift-lock — it is
        legitimately read a SECOND time, in `_find_reusable_trail`, which
        answers a different question («may this outcome be COPIED»); the
        comment there says why the two reads must not be merged."""
        if trail.verdict in SILENT_VERDICTS:
            # The slot card is the whole confirmation. The trail still records
            # WHICH file and why, which is exactly what this event is for.
            logger.info(
                "lab_intake_outcome_silent",
                file_id=trail.file_id,
                verdict=trail.verdict.value,
            )
            return None
        if trail.verdict in BRAIN_WORDED_VERDICTS:
            await self._fork_refusal(ctx, trail)
            return None
        # QUEUED — legacy-read only (no writer since lab-one §4.16): a dev
        # trail row repainted by the poller stays silent instead of forking.
        logger.info(
            "lab_intake_outcome_legacy_silent",
            file_id=trail.file_id,
            verdict=trail.verdict.value,
        )
        return None

    async def _fork_refusal(self, ctx: _FileCtx, trail: FileTrail) -> None:
        """Hand a refused file's FACTS to the brain so IT tells the room, in
        its own words (owner 2026-08-09: no canned refusal replies — the
        sentence is always Claude's, only the fact is code's).

        A STATEMENT, not a question: nothing is pending, so — unlike
        `_fork_exception` — nothing is stashed and no answer is awaited (the
        brain may still ASK when its principles call for it, e.g. an unclear
        file — that is its judgment, not this seam's)."""
        if self._conductor is None:
            # Deliberately NOT `_fork_exception`'s park-and-page. That protects
            # an UNDECIDED file, which would otherwise be LOST. This one is
            # already RECORDED — only the sentence is missing, and parking it
            # would re-run a decided file forever.
            logger.warning(
                "lab_refusal_no_conductor",
                send_id=ctx.send_id,
                file_id=ctx.file_id,
                verdict=trail.verdict.value,
            )
            return
        record = await self._files.by_telegram_file_id(ctx.file_id)
        # `refused:` is a plain literal in the marker grammar, deliberately NOT
        # an `EscalationReason` member: nothing is pending here, the code
        # DECIDED. A `None` record degrades to «[file] …», the shipped behaviour.
        head = file_marker_line(
            record.id if record is not None else None, FileCategory.ANALYSIS_FORM
        )
        detail = await self._refusal_detail(ctx, trail)
        marker = (
            f"{head} [refused: reason={trail.verdict.value}{detail}] "
            f"{trail.seen_description}".rstrip()
        )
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
        logger.info(
            "lab_refusal_forked",
            send_id=ctx.send_id,
            file_id=ctx.file_id,
            verdict=trail.verdict.value,
        )

    async def _refusal_detail(self, ctx: _FileCtx, trail: FileTrail) -> str:
        """The per-verdict extra facts the brain needs to word the refusal."""
        if trail.verdict is FileVerdict.REJECTED_WRONG_DOB:
            # Read FRESH at fork time, so a passport corrected since the match
            # is the date the room is told about (the self-heal §2.1 buys).
            passport = await self._repo.contact_dob(ctx.send_id)
            printed = trail.printed_dob.isoformat() if trail.printed_dob else "?"
            passport_str = passport.isoformat() if passport else "?"
            return f" printed={printed} passport={passport_str}"
        if (
            trail.verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN
            and trail.duplicate_of_name
        ):
            return f" other_girl={trail.duplicate_of_name}"
        if trail.verdict is FileVerdict.REJECTED_OLD and trail.form_date:
            return f" form_date={trail.form_date.isoformat()} limit_days={MAX_AGE_DAYS}"
        return ""

    async def _finalize_recorded(
        self, ctx: _FileCtx, trail: FileTrail, snapshot: LabSnapshot
    ) -> bool:
        """intake_file success path: the operator run left a `FileTrail` entry —
        POST the single outcome reply anchored on the file, persist its id (the
        poller's idempotency marker), sync both cards, then the completeness
        check. Returns True when the file needs no retry."""
        outcome_row = ctx.queue_id if ctx.queue_id is not None else ctx.queue_row_id
        try:
            mid = await self._post_trail_outcome(trail, ctx=ctx)
            if outcome_row is not None and mid is not None:
                await self._repo.set_queue_reply(outcome_row, mid)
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
                fc_error = await self.complete_collection(
                    ctx.send_id, group_id=ctx.group_id, operator_id=ctx.operator_id
                )
        except Exception as exc:
            logger.exception("lab_intake_completion_raised")
            fc_error = f"complete_collection raised: {exc}"
        if fc_error:
            # H1: re-attempt the completeness check. On attempt-0 we own the
            # journal row → re-due it here; on a poller RETRY (queue_id is None,
            # the poller owns the row) we MUST still return False so the poller
            # bumps + re-attempts — otherwise a first-time record whose
            # completion errors would be marked done and the 🟢 flip + sink
            # report lost forever (code-review #1). The failure already
            # surfaced at ERROR via complete_collection.
            if ctx.queue_id is not None:
                await self._repo.redue(
                    ctx.queue_id,
                    next_attempt_at=now_tashkent()
                    + timedelta(seconds=retry_seconds("transient")),
                    category="transient",
                )
            logger.info("lab_intake_completed", outcome="completion_failed")
            return False
        if ctx.queue_id is not None:
            await self._repo.mark_done(ctx.queue_id)
        logger.info("lab_intake_completed", outcome=trail.verdict.value)
        return True

    async def finish_manual_place(self, send_id: int, *, operator_id: int) -> None:
        """After a MANUAL place (the `place_file` hand): repaint the cards and
        run the completeness check — the halves of `_finalize_recorded` the
        hand was skipping (found live 2026-08-10: PAP landed in the DB, the
        card stayed 35/39 until the next unrelated repaint). The placed file
        can also be the LAST one, so «собрано» must be able to fire here.
        Best-effort like every render: a failure is loud, never a refusal —
        the record itself already committed."""
        send = await self._repo.get(send_id)
        cfg = self._registry.get(send.lab_id) if send is not None else None
        if send is None or cfg is None:
            logger.warning("lab_manual_place_no_surface", send_id=send_id)
            return
        snapshot = await self._repo.read_snapshot(send_id)
        group_id = cfg.primary_room.group_id
        try:
            await self._sync_card(send_id, group_id, snapshot)
        except Exception:
            logger.exception("lab_manual_place_render_failed")
        try:
            if is_complete(snapshot) and not snapshot.collected:
                error = await self.complete_collection(
                    send_id, group_id=group_id, operator_id=operator_id
                )
                if error:
                    logger.error(
                        "lab_manual_place_completion_error",
                        send_id=send_id,
                        error=error,
                    )
        except Exception:
            logger.exception("lab_manual_place_completion_raised")

    async def repaint_from_trail(
        self,
        *,
        send_id: int,
        file_id: str,
        file_kind: FileKind,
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
        it. Returns whether it repainted + any completion error (H1) + the posted
        message id (None when nothing was posted)."""
        force_lang(OPERATOR_ROOM_LANGUAGE)
        snapshot = await self._repo.read_snapshot(send_id)
        trail = _last_trail(snapshot, file_id)
        if trail is None:
            return RepaintOutcome(repainted=False)
        fc_error: str | None = None
        posted_message_id: int | None = None
        with bound_contextvars(lab_send_id=send_id):
            try:
                if reply_id is None:
                    posted_message_id = await self._post_trail_outcome(
                        trail,
                        ctx=_FileCtx(
                            send_id=send_id,
                            file_id=file_id,
                            file_kind=file_kind,
                            group_id=group_id,
                            thread_id=thread_id,
                            operator_id=operator_id,
                            # TODAY's behaviour, preserved on purpose: this path
                            # never had the file's message id, so a repainted
                            # outcome is unanchored. Anchoring it properly is a
                            # PRE-EXISTING gap (queue §9's rule vs the persisted
                            # `QueueRow.source_message_id`), journaled to the
                            # selfheal DB rather than fixed inside this phase.
                            source_message_id=None,
                            queue_id=None,
                            queue_row_id=None,
                        ),
                    )
                await self._sync_card(send_id, group_id, snapshot)
            except Exception:
                # A recorded file is NEVER parked (#11), the _finalize_recorded
                # contract mirrored onto the poller path (post-work): a
                # POST/render blip is loud, not queued — without this, five
                # transient Telegram hiccups dead-letter a file whose analysis
                # is already correctly slotted, and the completeness check
                # below never runs.
                logger.exception("lab_intake_render_failed")
            try:
                if is_complete(snapshot) and not snapshot.collected:
                    fc_error = await self.complete_collection(
                        send_id, group_id=group_id, operator_id=operator_id
                    )
            except Exception as exc:
                # F3, as in _finalize_recorded: a RAISED completion and a
                # RETURNED error are treated alike — both ride
                # RepaintOutcome.completion_error into the poller's re-due.
                logger.exception("lab_intake_completion_raised")
                fc_error = f"complete_collection raised: {exc}"
        return RepaintOutcome(
            repainted=True,
            completion_error=fc_error,
            posted_message_id=posted_message_id,
        )

    async def _find_reusable_trail(
        self, snapshot: LabSnapshot, content_hash: str, *, send_id: int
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
            if entry.verdict in BRAIN_WORDED_VERDICTS:
                # The stored outcome can be STALE: her passport DOB may have been
                # corrected since (the exact self-heal design §2.1 buys), and
                # copying the old rejection would re-reject a now-valid form
                # forever. One paid read is the price of correctness here.
                #
                # HERE, not in `_reuse_known_file`: the copy-the-verdict logic
                # there must never SEE a wrong-dob row. Reading the same set in
                # two places is not the defect the silence drift-lock forbids —
                # `_post_trail_outcome` asks «should this file SPEAK», this asks
                # «may this stored outcome be COPIED», exactly the distinction
                # the shipped code already draws with `_ACCEPT_VERDICTS`.
                continue
            if entry.file_id not in prior_ids:
                continue
            if entry.verdict in _ACCEPT_VERDICTS and not (
                await self._repo.is_file_slotted(send_id, entry.file_id)
            ):
                # The stored ACCEPT lost its evidence: no slotting-journal row
                # holds these bytes any more (the fill was undone after the
                # fact). Copying it would answer «duplicate» about an EMPTY
                # slot (proven live 2026-08-07 — a surgically un-slotted anketa
                # page bounced as 🔁 on re-send). One paid read re-earns truth.
                return None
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
        # Routed through the SAME seam on purpose, even though this verdict is
        # already converted to DUPLICATE before rendering: otherwise «one place»
        # would really be «two places and an exception» (lab-one §4.15).
        # `mutate` appended `entry` last, so it IS `new_snap.trail[-1]` — no
        # lookup needed to find the row this call just wrote.
        mid = await self._post_trail_outcome(new_snap.trail[-1], ctx=ctx)
        outcome_row = ctx.queue_id if ctx.queue_id is not None else ctx.queue_row_id
        if outcome_row is not None and mid is not None:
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

    async def _match_and_record(
        self,
        ctx: _FileCtx,
        *,
        mime: str,
        record_id: int | None,
        disarm_sibling_belt: bool = False,
    ) -> _MatchOutcome:
        """lab-one §4.13, the whole of step 5: read → match → record, or fork.

        NOTHING here spends a Claude turn on a clean file — that is the phase's
        headline guarantee."""
        try:
            facts = await self._perceive(
                ctx.file_id, mime=mime, operator_id=ctx.operator_id
            )
        except Exception as exc:
            logger.exception("lab_perceive_raised", file_id=ctx.file_id)
            return _MatchOutcome(error=f"perception raised: {exc}")
        if facts.infra_error is not None:
            # INFRA (the eye itself is down / out of quota), not «this file is
            # unreadable»: the file was never really looked at, so it PARKS and
            # the poller retries. A business-unreadable file escalates instead —
            # asking the girl for a clearer photo is the right answer there, and
            # retrying identical bytes would never change it.
            return _MatchOutcome(error=f"vision infra: {facts.infra_error.value}")
        snapshot = await self._repo.read_snapshot(ctx.send_id)
        passport_dob: date | None = None
        siblings: tuple[str, ...] = ()
        if ctx.file_kind != "video":
            # Two indexed point queries. NOT cached and NOT denormalized: the
            # fresh read is the whole self-heal (design §2.1) — a passport DOB
            # the manager corrects mid-send must fix the gate at once. A VIDEO
            # skips both: a clip prints neither a name nor a date.
            passport_dob = await self._repo.contact_dob(ctx.send_id)
            siblings = tuple(await self._repo.arrived_sibling_names(ctx.send_id))
        verdict = match_perception(
            facts,
            snapshot,
            ctx.file_kind,
            passport_dob=passport_dob,
            arrived_sibling_names=siblings,
            disarm_sibling_belt=disarm_sibling_belt,
        )
        if isinstance(verdict, Escalation):
            logger.info(
                "lab_slot_escalated",
                file_id=ctx.file_id,
                reason=verdict.reason.value,
                detail=verdict.detail,
            )
            # The belt's OWN escalation, told apart from any other
            # DISPUTED_MATCH (which also fires for a two-slot analysis name) by
            # the detail substring. A CODE-to-CODE contract inside one module
            # pair, asserted on BOTH sides by
            # `test_the_belt_escalation_detail_is_the_one_the_service_keys_on`
            # so a reword breaks loudly instead of silently disabling the
            # once-per-pack question.
            belt = (
                verdict.reason is EscalationReason.DISPUTED_MATCH
                and "also matches arrived sibling" in verdict.detail
            )
            if not await self._fork_exception(
                ctx,
                escalation=verdict,
                record_id=record_id,
                # The SAME one-liner the trail stores for a matched file, built
                # from the reading the eye already made — so an exception costs
                # no extra read.
                seen=seen_description(facts),
                # The FLAGGED name only, never the whole `siblings` read
                # (Post-work reviewer finding): the stash feeds
                # `mixup_cleared_names`, and clearing every girl who merely
                # happened to be arrived would disarm the belt for pairs the
                # worker was never asked about — a later misfiled form of an
                # unasked near-name pair would then slot silently, the exact
                # false ACCEPT the matcher's docstring calls the one
                # unacceptable error.
                sibling_names=((verdict.sibling,) if belt and verdict.sibling else ()),
            ):
                # No conductor wired: the file has nowhere to be answered. It
                # must PARK and page — never be marked handled, which would
                # drop it silently (caught by the no-conductor test).
                return _MatchOutcome(
                    error=f"no conductor for escalation {verdict.reason.value}"
                )
            return _MatchOutcome(forked=True)
        if verdict.unresolved_rows:
            # Owner 2026-08-09 (the hybrid): rows the dictionary could not
            # place go to the BRAIN, which picks a panel item by MEANING —
            # or refuses humanly. Never silent loss again.
            verdict = await self._resolve_rows_with_brain(ctx, verdict, snapshot)
        logger.info(
            "lab_slot_matched",
            file_id=ctx.file_id,
            slots=[d.panel_item for d in verdict.decisions],
            in_panel=verdict.in_panel,
        )
        await self.record(
            send_id=ctx.send_id,
            inp=dataclasses.replace(verdict, file_id=ctx.file_id),
            operator_id=ctx.operator_id,
            file_kind=ctx.file_kind,
            # T15b: the ф3 blood hook's road. `record()` enum-validates the
            # printed group and only fires the sink when the blood slot closed
            # on THIS call, so passing it unconditionally is safe.
            blood_type=verdict.blood_group,
            sibling_belt_disarmed=disarm_sibling_belt,
        )
        return _MatchOutcome()

    async def _perceive(
        self, file_id: str, *, mime: str, operator_id: int
    ) -> DocumentFacts:
        """The prefetched reading, or a live one. A miss is only slower, never
        wrong (the prefetch component's shipped contract)."""
        if self._prefetcher is not None:
            claimed = await self._prefetcher.claim(file_id)
            if claimed is not None:
                return claimed
        if self._reader is None:
            return DocumentFacts.unreadable()
        return await self._reader.read(
            telegram_id=operator_id,
            prompt=perception_prompt_for(mime, surface=Surface.LAB_OPERATOR),
            file_id=file_id,
            surface=Surface.LAB_OPERATOR,
            # Unconditional here: this seam is lab-only by construction. The
            # per-surface reasoning is in libs/vision/prefetch.py::_read — the
            # lab schema declares every field this service's matcher reads, so
            # constraining the answer is a contract, not a truncation. The
            # Claude fallback eye DELETES the schema (claude_reader.py) and
            # stays unconstrained by design; do not "fix" that.
            response_schema=perception_schema_for(mime, surface=Surface.LAB_OPERATOR),
        )

    async def _fork_exception(
        self,
        ctx: _FileCtx,
        *,
        escalation: Escalation,
        record_id: int | None,
        seen: str,
        sibling_names: Sequence[str] = (),
    ) -> bool:
        """lab-one §4.13: the ONE conversational operator answers this file.

        Generalizes the shipped glance fork (row 27) — the SAME
        `file_marker_line` carries the file. The design gives the marker THREE
        parts and all three earn their place:

        `[file f<id>] <category> [<reason>: <detail>] <what the eye saw>`

        The REASON is the classification the code decided with, byte-identical
        to `EscalationReason`, so the brain answers the right one of the four
        cases instead of inferring it from a debug string. The DETAIL is the
        evidence behind that call. The last part is the perception one-liner —
        without it the brain knows nothing about the document, and saying
        anything specific would cost a second paid read of a file the eye has
        already read. The operator answers by principle; the wording is always
        its own."""
        if self._conductor is None:
            logger.warning(
                "lab_glance_no_conductor",
                file_id=ctx.file_id,
                reason=escalation.reason.value,
            )
            return False
        category = _ESCALATION_CATEGORY.get(escalation.reason, FileCategory.OTHER)
        marker = (
            f"{file_marker_line(record_id, category)} "
            f"[{escalation.reason.value}: {escalation.detail}] {seen}".rstrip()
        )
        # §4.6a: ONE mix-up question per PACK, asked on the FIRST form (owner
        # 2026-08-05). A later sibling-ambiguous file of the same send joins the
        # stash SILENTLY — the worker is answering one identity question about
        # the whole pack, not one per form. Scoped to the belt's OWN entries, so
        # an unreadable file still gets its own reply while the question hangs.
        deduplicated = bool(sibling_names) and any(
            entry.sibling_names
            for entry in await self._read_pending_files(ctx.group_id, ctx.thread_id)
        )
        if not deduplicated:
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
                    # queue №9 (C22): ONE reply PER FILE. Without this the
                    # conductor folds a pack of escalated forms into one turn
                    # and the worker gets a single answer about all of them,
                    # anchored to none.
                    own_batch=True,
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
                sibling_names=tuple(sibling_names),
            ),
        )
        # BOTH branches mark the row done. Without it on the deduplicated one
        # the file's journal row stays `processing`, the poller reclaims it at
        # the crash deadline, finds no trail, re-runs the whole intake — and
        # asks a SECOND question about a pack already asked about.
        if ctx.queue_id is not None:
            await self._repo.mark_done(ctx.queue_id)
        if deduplicated:
            logger.info(
                "lab_sibling_question_deduplicated",
                send_id=ctx.send_id,
                file_id=ctx.file_id,
            )
            return True
        if sibling_names:
            logger.info(
                "lab_sibling_belt_armed",
                send_id=ctx.send_id,
                file_id=ctx.file_id,
                sibling=sibling_names[0],
            )
        logger.info(
            "lab_glance_forked",
            send_id=ctx.send_id,
            file_id=ctx.file_id,
            category=category.value,
            reason=escalation.reason.value,
            files_row_id=record_id,
        )
        return True

    def _topic_state(self, group_id: int, thread_id: int | None) -> FSMContext:
        """The topic's FSM context — the ONE place the key is built, so the
        writer (`_stash_pending_file`), the reader (`_read_pending_files`) and
        the lab runner's fate hook can never drift onto different keys."""
        return FSMContext(
            storage=self._storage,
            key=StorageKey(
                bot_id=self._bot.id,
                chat_id=group_id,
                user_id=group_id,
                thread_id=thread_id,
            ),
        )

    async def _stash_pending_file(
        self, *, group_id: int, thread_id: int | None, entry: PendingGlanceFile
    ) -> None:
        """Append one entry to the topic FSM's `pending_files` list (Redis-backed,
        restart-safe). Built exactly as the lab runner builds its FSMContext so the
        fate hook and the ✅/◀ commit read the same key."""
        state = self._topic_state(group_id, thread_id)
        data = await state.get_data()
        pending = [*data.get("pending_files", []), entry.dump()]
        await state.update_data(pending_files=pending)

    async def _read_pending_files(
        self, group_id: int, thread_id: int | None
    ) -> list[PendingGlanceFile]:
        """The topic's stash, parsed. A malformed entry is dropped, never
        raised — the stash must not be able to block an intake."""
        data = await self._topic_state(group_id, thread_id).get_data()
        parsed = (PendingGlanceFile.parse(raw) for raw in data.get("pending_files", []))
        return [entry for entry in parsed if entry is not None]

    async def resolve_mixup_answer(
        self, *, send_id: int, group_id: int, thread_id: int, facts: dict[str, Any]
    ) -> MixupOutcome:
        """The worker answered the ONE mix-up question (§4.6a).

        «No mix-up» → every stashed BELT file is handed back for a re-run with
        the belt disarmed, and the siblings the answer covered are remembered on
        her send so later files of the pack pass without asking again.
        «Mixed up» → the whole stashed tail is dropped, nothing is written; the
        worker files those forms where they belong.

        BOTH branches clear the belt's entries. Leaving them would keep the
        once-per-pack check permanently true — so a genuinely NEW sibling could
        never be asked about — and a later RELAY_OUT confirm would carry them as
        «the glance files it answers»."""
        entries = await self._read_pending_files(group_id, thread_id)
        belt = [e for e in entries if e.sibling_names]
        token = facts.get("file")
        mixed_up = facts.get("mixed_up")
        # `isinstance(v, bool)` on purpose: an int 1 is NOT an answer. The token
        # only VALIDATES that the answer belongs to a hanging question (§5.11's
        # hallucination bound) — the question is per-PACK, so it never selects
        # WHICH files re-run.
        if (
            not belt
            or not isinstance(mixed_up, bool)
            or not any(f"[file {token}]" in e.marker for e in belt)
        ):
            logger.warning(
                "lab_mixup_answer_unmatched",
                send_id=send_id,
                file=token,
                belt_entries=len(belt),
            )
            return MixupOutcome(mixed_up=False)
        keep = [e for e in entries if not e.sibling_names]
        await self._topic_state(group_id, thread_id).update_data(
            pending_files=[e.dump() for e in keep]
        )
        if not mixed_up:
            try:
                await self._remember_cleared_siblings(send_id, belt)
            except (asyncpg.PostgresError, asyncpg.InterfaceError):
                # The mark is only the ask-once optimisation; the RESUBMIT is
                # the promise. The stash is already cleared above, so raising
                # here would drop the girl's forms from every durable record —
                # degrade to «a later file of the pack may ask again» and let
                # the error topic hear about it (error-handling.md §5).
                logger.exception("lab_mixup_cleared_mark_failed", send_id=send_id)
        # The stash stores `file_kind` as a plain str (JSON), but the value was
        # WRITTEN by `_fork_exception` from `ctx.file_kind` — ours, never a
        # model's — so the cast restores what the round trip erased. A junk
        # value could only come from a hand-edited FSM entry, and even then it
        # degrades: `MIME_BY_KIND.get` falls back and the download reads it as
        # a non-video.
        files = tuple((e.file_id, cast("FileKind", e.file_kind)) for e in belt)
        logger.info(
            "lab_mixup_answer_received",
            send_id=send_id,
            mixed_up=mixed_up,
            files=[f for f, _ in files],
        )
        return MixupOutcome(mixed_up=mixed_up, files=() if mixed_up else files)

    async def _remember_cleared_siblings(
        self, send_id: int, belt: list[PendingGlanceFile]
    ) -> None:
        """Union the answered siblings onto the snapshot's ROUND-scoped mark,
        deduped and order-stable, so later files of the pack pass the belt
        without a second question."""
        answered = [name for entry in belt for name in entry.sibling_names]

        def mutate(snap: LabSnapshot) -> tuple[LabSnapshot, list[LabEventRow]]:
            merged = list(snap.mixup_cleared_names)
            merged += [n for n in answered if n not in merged]
            return snap.model_copy(update={"mixup_cleared_names": tuple(merged)}), []

        await self._repo.apply_to_snapshot(send_id, mutate)

    async def complete_collection(
        self, send_id: int, *, group_id: int, operator_id: int
    ) -> str | None:
        """Close the round when the panel is full (lab-one §4.14).

        Deviations or findings exist → `mark_collected` DIRECTLY: the accordion
        already carries the data and F2-59 demands no summary. ALL-NORMAL → ONE
        system turn on the topic operator that returns the two texts via
        `[[FACTS:]]`, then `mark_collected`.

        The summary turn does NOT ride `run_topic_turn` (Clarify C2, pinned by
        `tests/libs/flows/test_brain_markers_silent_contract.py`): that engine
        drops `[[FACTS:]]` on a silent turn and POSTS a fallback question into
        the girl's topic. Here nothing can post, because this path has no
        posting call at all — a structural guarantee, not a contractual one.

        Returns None on success, or the error text (H1 — the caller re-dues)."""
        force_lang(OPERATOR_ROOM_LANGUAGE)
        snapshot = await self._repo.read_snapshot(send_id)
        if snapshot.collected:
            return None  # idempotent: a re-dued row must not re-run the turn
        composed_ru: str | None = None
        composed_uz: str | None = None
        if _all_normal(snapshot):
            composed, error_text = await self._compose_collected_summary(
                send_id, operator_id=operator_id
            )
            if error_text is not None:
                classified = ClaudeBannerTemplates.classify_error(error_text)
                await self._throttled_error_topic(classified, error_text)
                return error_text
            composed_ru, composed_uz = composed
        result = await self.mark_collected(
            send_id,
            operator_id=operator_id,
            composed_ru=composed_ru,
            composed_uz=composed_uz,
        )
        if not result.get("ok"):
            reason = str(result.get("reason", "unknown"))
            logger.error("lab_collect_refused", send_id=send_id, reason=reason)
            return f"mark_collected refused: {reason}"
        snapshot = await self._repo.read_snapshot(send_id)
        if snapshot.collected:
            await self._sync_card(send_id, group_id, snapshot)
            logger.info("lab_collected_confirmed", send_id=send_id)
        return None

    async def _resolve_rows_with_brain(
        self,
        ctx: _FileCtx,
        verdict: SlottingInput,
        snapshot: LabSnapshot,
    ) -> SlottingInput:
        """The hybrid's second layer (owner 2026-08-09): rows the alias
        dictionary could not place are mapped BY MEANING in one direct brain
        turn — strictly onto her own panel ids, validated by code. A row the
        brain refuses (a related-but-DIFFERENT test, «общий Т3» vs «свободный
        Т3») is not filed; its human sentence rides a `rows_unmatched` fork.
        The brain failing entirely degrades to today's behaviour — the matched
        part still files, the loss is at least LOUD."""
        rows = verdict.unresolved_rows
        panel = {
            item.id: item.label_ru
            for item in panel_items(snapshot.program)
            if any(s.panel_item == item.id for s in snapshot.slots)
        }
        # Fix 2 (owner 2026-08-09): rows are NUMBERED and the brain answers by
        # NUMBER — echoing a free-text row name back through a model is how the
        # «[date] tail» silently ate HbA1c (the string came back normalized and
        # the exact-match lookup found nothing). An index cannot be respelled.
        row_lines = "\n".join(
            f"{i}. {r.name} ({r.why})" for i, r in enumerate(rows, start=1)
        )
        panel_lines = "\n".join(f"- {pid}: {label}" for pid, label in panel.items())
        prompt = (
            "ROLE: lab-row-mapping\n"
            f"PLACE: send {ctx.send_id}\n"
            "These printed analysis rows matched no panel item by dictionary:\n"
            f"{row_lines}\n"
            "Her panel (id: name):\n"
            f"{panel_lines}\n"
            "Map each row to the ONE panel id that is THE SAME analysis by "
            "meaning — spelling, language and lab-specific wording may differ. "
            "A related but DIFFERENT test is NOT a match (total vs free "
            "hormone, общий vs свободный, IgG vs IgM): use null and say why "
            "in `note`, one short human clause. Answer each row by its NUMBER. "
            "Answer with NOTHING but the facts line:\n"
            '[[FACTS: {"kind": "row_mapping", "mappings": [{"row": <number>, '
            '"slot": "<panel id or null>", "note": "…"}]}]]'
        )
        mappings = await self._run_row_mapping_turn(ctx.send_id, prompt)
        if mappings is None:
            return verdict
        merged_decisions = list(verdict.decisions)
        added, notes = _apply_row_mappings(
            mappings, rows, panel=panel, decisions=merged_decisions
        )
        logger.info(
            "lab_row_mapping_applied",
            send_id=ctx.send_id,
            file_id=ctx.file_id,
            mapped=added,
            unmapped=len(notes),
        )
        if notes and not merged_decisions:
            # NOTHING mapped: the record path right after this will refuse the
            # whole file as not-in-panel with its own brain-worded reply — a
            # second rows_unmatched fork here would say the same thing twice.
            logger.info(
                "lab_row_mapping_all_refused",
                send_id=ctx.send_id,
                file_id=ctx.file_id,
                rows=notes,
            )
            return dataclasses.replace(
                verdict, decisions=[], in_panel=False, unresolved_rows=[]
            )
        if notes:
            # Fix 6 (owner 2026-08-09): a row the panel does not want — the lab
            # did an EXTRA or a WRONG (related-but-different) test — is a
            # business signal about the lab, not just room chatter. ERROR level
            # so `TelegramErrorHandler` forwards it to the error topic; the
            # LAB-MISMATCH tag keeps these greppable and visually distinct.
            logger.error(
                "LAB-MISMATCH lab_rows_unplaced",
                send_id=ctx.send_id,
                file_id=ctx.file_id,
                girl=snapshot.passport_name,
                rows=notes,
            )
        if notes and self._conductor is not None:
            record = await self._files.by_telegram_file_id(ctx.file_id)
            head = file_marker_line(
                record.id if record is not None else None,
                FileCategory.ANALYSIS_FORM,
            )
            marker = (
                f"{head} [refused: reason=rows_unmatched rows='{'; '.join(notes)}'] "
                f"{verdict.seen_description}".rstrip()
            )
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
        return dataclasses.replace(
            verdict,
            decisions=merged_decisions,
            in_panel=bool(merged_decisions),
            unresolved_rows=[],
        )

    async def _run_row_mapping_turn(
        self, send_id: int, prompt: str
    ) -> list[dict[str, Any]] | None:
        """One direct turn on the topic operator; None = degrade (loud)."""
        if self._dialog is None:
            logger.warning("lab_row_mapping_no_dialog", send_id=send_id)
            return None
        logger.info("lab_row_mapping_started", send_id=send_id)
        final_text = ""
        try:
            async for event in self._dialog.send(
                send_id, prompt, remember=True, tool_context=None
            ):
                if event.kind == "error":
                    logger.warning(
                        "lab_row_mapping_failed", send_id=send_id, error=event.text
                    )
                    return None
                if event.kind in {"end", "text"}:
                    final_text = event.text or final_text
        except Exception:
            logger.exception("lab_row_mapping_raised", send_id=send_id)
            return None
        facts_raw = parse_reply_markers(final_text).facts
        if not facts_raw:
            logger.warning("lab_row_mapping_no_facts", send_id=send_id)
            return None
        try:
            facts = json.loads(facts_raw)
        except (TypeError, ValueError):
            logger.warning("lab_row_mapping_unparseable", send_id=send_id)
            return None
        mappings = facts.get("mappings")
        if not isinstance(mappings, list):
            logger.warning("lab_row_mapping_shapeless", send_id=send_id)
            return None
        logger.info("lab_row_mapping_completed", send_id=send_id, count=len(mappings))
        return [m for m in mappings if isinstance(m, dict)]

    async def _compose_collected_summary(
        self, send_id: int, *, operator_id: int
    ) -> tuple[tuple[str, str], str | None]:
        """ONE direct turn on the topic operator for the all-normal summary.

        Same session key as the girl's dialog, so it is the SAME operator with
        its memory hot (D5). Reads the stream, parses `[[FACTS:]]` in lab code.
        Returns ((ru, uz), None) or (("", ""), error)."""
        # `_started`, not `_requested`: the park-wide pairing guard
        # (logging.md §13) pairs `*_started` with `*_completed`.
        logger.info("lab_collect_summary_started", send_id=send_id)
        snapshot = await self._repo.read_snapshot(send_id)
        prompt = (
            "ROLE: lab-collected-summary\n"
            f"PLACE: send {send_id}, {snapshot.passport_name or 'the girl'}\n"
            "Every result of her panel is normal. Compose the collected summary "
            "for her manager's card: one or two sentences, her own words, no "
            "system vocabulary. Answer with NOTHING but the facts line:\n"
            '[[FACTS: {"kind": "collected_summary", "composed_ru": "…", '
            '"composed_uz": "…"}]]'
        )
        if self._dialog is None:
            return ("", ""), "no dialog manager wired for the collected summary"
        final_text = ""
        error_text: str | None = None
        try:
            async for event in self._dialog.send(
                send_id, prompt, remember=True, tool_context=None
            ):
                if event.kind == "error":
                    error_text = event.text
                elif event.kind in {"end", "text"}:
                    final_text = event.text or final_text
        except Exception as exc:
            logger.exception("lab_collect_summary_raised", send_id=send_id)
            return ("", ""), f"collected summary raised: {exc}"
        if error_text:
            return ("", ""), error_text
        facts_raw = parse_reply_markers(final_text).facts
        if not facts_raw:
            return ("", ""), "collected summary carried no [[FACTS:]] line"
        try:
            facts = json.loads(facts_raw)
        except (TypeError, ValueError):
            return ("", ""), f"collected summary FACTS unparseable: {facts_raw!r}"
        ru = str(facts.get("composed_ru", "") or "")
        uz = str(facts.get("composed_uz", "") or "")
        if not ru or not uz:
            return ("", ""), "collected summary missing composed_ru/composed_uz"
        logger.info("lab_collect_summary_completed", send_id=send_id)
        return (ru, uz), None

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
        if self._transport is LabTransportMode.CLOUD and file.file_size is None:
            # §4.18's pre-flight cannot judge a size Telegram did not send —
            # proceed (refusing a possibly-small file would be a false
            # rejection), but say so: if the download then hangs into the park
            # loop, this line is the only trace that the guard was bypassed.
            logger.warning("lab_size_preflight_bypassed", file_id=file_id)
        if (
            self._transport is LabTransportMode.CLOUD
            and file.file_size is not None
            and file.file_size > CLOUD_FILE_SIZE_LIMIT_BYTES
        ):
            # lab-one §4.18: on a CLOUD session the bytes stream through this
            # process and stop at ~20 MB. Refusing NOW is an honest, certain
            # rejection; attempting it is a 28 s hang followed by a park loop
            # nobody in the topic can read.
            raise FileTooLargeForCloudError(file_id)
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
        # lab-one §4.18: the cloud branch gets the LONG timeout — aiogram's 30 s
        # default is what a big clip runs out of. On the LOCAL server this call
        # reads from disk and the timeout never applies.
        await self._bot.download(
            file, destination=str(scratch), timeout=DOWNLOAD_TIMEOUT_LONG_S
        )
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
        """A download that exhausted its inline retries: re-due the journal row
        so the poller picks it up, SILENTLY.

        lab-one §4.16: the «retrying» notice is gone. At most ONE visible
        outcome per file — a retry that will probably succeed is not an
        outcome, and the poller's dead-letter line remains the single terminal
        notice when the retries really are exhausted. On a poller re-run
        queue_id is None and the returned False bumps/dead-letters the row."""
        if queue_id is not None:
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
        compose: Callable[[], str],
        *,
        source_message_id: int | None,
        send_id: int | None = None,
    ) -> int:
        """Post the file's single outcome/notice reply (f8c row 24): a native reply
        to the FILE message when its id is known, else a plain post into the thread
        (legacy NULL rows — accepted degrade, clarify 2). Returns the posted id.

        T38: `compose` is a CALLABLE, not a rendered string, because the line has
        to exist in every room's language and the bilingual templates hold both —
        re-rendering under each room's `force_lang` is exact and free, where
        translating a string we already have in two languages would be paying for
        a worse answer. With `send_id` and a mirror wired the line goes to every
        room of that send's lab; without them it posts here only, which is what
        every caller written before the two-rooms concept expects."""
        both = await self._post_outcome_in_every_room(
            compose, send_id=send_id, source_message_id=source_message_id
        )
        if both is not None:
            return both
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
            text=compose(),
            # F2-50: HTML mode for the <b> the notice templates carry. The
            # only callers left (owner 2026-08-09 — per-verdict refusals now
            # speak through the brain) are the poller's dead-letter line and
            # §4.18's file-too-large line, which carry no HTML-special
            # characters (verified).
            parse_mode="HTML",
            reply_parameters=reply_parameters,
        )
        return msg.message_id

    async def _post_outcome_in_every_room(
        self,
        compose: Callable[[], str],
        *,
        send_id: int | None,
        source_message_id: int | None,
    ) -> int | None:
        """The T38 arm: the same outcome in every room, each in its own words.

        None means «this caller has no rooms to fan out to» — a call site that
        did not pass the send, a lab absent from the registry, or a service built
        without a mirror. The caller then posts the single copy it always did.

        The lab is read off the SEND rather than threaded through every caller:
        the row has to be fetched anyway for the contact id, and one more
        parameter on four signatures would be four more chances to pass the
        wrong one.
        """
        if self._mirror is None or send_id is None:
            return None
        send = await self._repo.get(send_id)
        cfg = self._registry.get(send.lab_id) if send is not None else None
        if cfg is None:
            return None

        async def _render(language: RoomLanguage) -> str:
            force_lang(language)
            return str(compose())

        return await self._mirror.post_both(
            origin=cfg.primary_room,
            rooms=cfg.rooms_in_order,
            text=BotText(
                place="girl_topic",
                render=_render,
                send_id=send_id,
                contact_id=send.contact_id if send is not None else None,
                reply_to_message_id=source_message_id,
            ),
        )

    async def post_notice(
        self,
        group_id: int,
        thread_id: int,
        source_message_id: int | None,
        compose: Callable[[], str],
        *,
        send_id: int | None = None,
    ) -> int:
        """Poller entrypoint: post a one-off notice (the dead-letter line) as a fresh
        reply to the file. Replaces the retired `edit_reply` — the ladder anchor is
        gone (f8c row 24)."""
        return await self._post_outcome_reply(
            group_id,
            thread_id,
            compose,
            source_message_id=source_message_id,
            send_id=send_id,
        )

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
        """Repaint EVERY copy of this send's checklist card (queue §7).

        A thin delegate, not four `CardSyncDeps(...)` literals at the call sites.
        The seam itself moved to `features/board/card_sync.py` because
        `SendService` drives it too and lives in the REQUEST scope this
        APP-scoped service cannot reach."""
        await sync_card_copies(
            CardSyncDeps(
                sender=self._sender,
                repo=self._repo,
                files=self._files,
                bot=self._bot,
                # T31: every room's pair, each in its own language.
                rooms=self._rooms,
                registry=self._registry,
            ),
            send_id=send_id,
            group_id=group_id,
            snapshot=snapshot,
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


def _valid_blood_type(raw: str | None, *, send_id: int) -> str | None:
    """ф3 §4.3: the printed group is ADVISORY — re-validate against `BloodType`.

    Moved here from the retired `apps/lab/mcp_tools.py` (lab-one T15b) together
    with the caller. Unknown / garbage / UNKNOWN → None, so a misread form never
    persists a bad group; a genuinely garbage value is logged loud, since it
    means the eye read something the enum has never heard of.
    """
    if raw in _VALID_BLOOD_TYPES:
        return raw
    if raw not in (None, ""):
        logger.warning("lab_blood_type_rejected", send_id=send_id, raw=str(raw))
    return None
