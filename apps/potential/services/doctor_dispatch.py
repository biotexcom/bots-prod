"""DoctorDispatchService — the potential-side trigger of the doctor conveyor.

When a girl's lab work reads «собрано» the sink fires this (supervised f&f, D2 —
the lab tool never waits on doctor Telegram I/O). It reads the girl + her
effective program, dispatches through the `DoctorDispatcher` port, and writes the
`SENT_TO_DOCTOR` commit mark. The `_already_sent` SELECT-then-skip suppresses
duplicates under NORMAL sequencing (a completed dispatch is never redone); it is
NOT atomic, so genuine retry-safety against concurrency is the accepted
at-least-once trade-off (§4.5), narrowed by the sweep's `_IN_FLIGHT_WINDOW`. A
registry mis-seed / missing program returns False without writing — the sweep
(ф4 T15) retries + escalates so no girl is ever lost.
"""

from __future__ import annotations

import asyncio
import html as _html
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Any, NamedTuple, TypeVar, cast
from uuid import uuid4

import asyncpg
import structlog
from structlog.contextvars import bound_contextvars

from apps.potential.models.enums import EventType
from apps.potential.repositories.candidate_events_repo import (
    CandidateEventsRepository,
)
from apps.potential.services.duty_routing import duty_for_program
from apps.potential.services.track_state.effective_program import (
    compute_effective_program,
)
from libs.core.timezone import now_tashkent
from libs.doctor_link import (
    DoctorDispatcher,
    DoctorLinkDuty,
    DoctorNotConfiguredError,
    RoundKindLiteral,
)
from libs.lab_link import LabLinkProgram
from libs.telegram.markdown_html import md_to_telegram_html

logger = structlog.get_logger(__name__)

# The paging memory's key shape differs per sweep (dispatch keys on
# (contact_id, send_id); forwards key on contact_id) — tie the two together
# so a mismatched key cannot reach the wrong dict.
_PageKey = TypeVar("_PageKey")

_VALID_PROGRAMS = ("surrogate", "surrogate_donor", "donor")

_IN_FLIGHT_WINDOW = timedelta(minutes=2)  # closes the race with the inline attempt
_STALE_AFTER = timedelta(hours=1)  # error-topic escalation threshold

# Pending = ANALYSES_COLLECTED with no SENT_TO_DOCTOR for the same send_id (C6: no
# new index — the event_type index + the per-girl (contact_id, created_at) index).
_PENDING_SQL = """
SELECT ce.contact_id,
       (ce.payload->>'send_id')::bigint AS send_id,
       max(ce.created_at) AS collected_at
FROM call_bot.candidate_events ce
WHERE ce.event_type = 'analyses_collected'
  AND NOT EXISTS (
      SELECT 1 FROM call_bot.candidate_events s
      WHERE s.contact_id = ce.contact_id
        AND s.event_type = 'sent_to_doctor'
        AND s.payload->>'send_id' = ce.payload->>'send_id')
GROUP BY ce.contact_id, ce.payload->>'send_id'
HAVING max(ce.created_at) < $1
"""

# The §4.1-5 forward guarantee (fix-5 F2-68 case-4): a surrogate_donor girl
# whose latest d1 verdict — of ANY kind, rejects included — has NO
# sent_to_doctor (duty=donor_verdict) newer than that verdict. The instant
# path (doctor_sink.fire_forward) fires on every such verdict too; this sweep
# is its belt. (The ф6 donor-try node that used to own the reject case —
# record_donor_answer — retired at T14.) Same C6 no-new-index rule as
# _PENDING_SQL.
_FORWARD_PENDING_SQL = """
SELECT dv.contact_id,
       max(dv.created_at) AS verdict_at
FROM call_bot.candidate_events dv
WHERE dv.event_type = 'doctor_verdict'
  AND dv.payload->>'duty' = 'surrogate_verdict'
  AND dv.payload->>'program' = 'surrogate_donor'
  -- fix-5 F2-68 case-4: NO kind filter. Owner 2026-07-26 «отказал первый —
  -- второму карточка ВСЁ РАВНО едет автоматом: его программа — его решение».
  -- The old list ('approved', 'cure_first', 'preliminary_approved') silently
  -- stranded a REJECTED queen, who never reached the second doctor at all.
  AND NOT EXISTS (
      SELECT 1 FROM call_bot.candidate_events s
      WHERE s.contact_id = dv.contact_id
        AND s.event_type = 'sent_to_doctor'
        AND s.payload->>'duty' = 'donor_verdict'
        AND s.id > dv.id)
GROUP BY dv.contact_id
HAVING max(dv.created_at) < $1
"""

# Strong-ref set so the supervised f&f dispatch tasks aren't GC'd mid-flight
# (async-python-patterns / error-handling.md §7).
_DISPATCH_TASKS: set[asyncio.Task[bool]] = set()

# Per-(contact_id, send_id) in-process serialization of the whole
# check→dispatch→insert body. TRIPWIRE: this closes the double-dispatch window
# ONLY because the bot is single-process/single-worker (main.md CRITICAL,
# architecture-LOCKED). If workers > 1 ever ship, replace with
# pg_try_advisory_lock — an asyncio.Lock cannot see another process.
# The at-least-once residue (crash AFTER the Telegram sends, BEFORE the
# SENT_TO_DOCTOR insert → the sweep re-sends) REMAINS by design (§4.5).
# Refcounted: the entry lives while ANY caller (holder or queued waiter)
# references it — a `.locked()`-based prune could pop the entry between the
# holder's release and a waiter's wake-up (release() resumes waiters via
# call_soon), letting a third trigger mint a SECOND lock for the same key and
# reopen the double-dispatch window (post-work reviewer finding, TOCTOU).
_DISPATCH_LOCKS: dict[tuple[int, int], tuple[asyncio.Lock, int]] = {}


@asynccontextmanager
async def _dispatch_lock(key: tuple[int, int]) -> AsyncIterator[None]:
    """Hold the per-(contact_id, send_id) refcounted lock (f7 T14 refactor —
    the one home for the acquire/release dance both dispatch and forward used
    to copy). No await between the read and the write-back — the
    single-threaded loop makes the refcount bump atomic."""
    lock, refs = _DISPATCH_LOCKS.get(key, (asyncio.Lock(), 0))
    _DISPATCH_LOCKS[key] = (lock, refs + 1)
    try:
        async with lock:
            yield
    finally:
        lock, refs = _DISPATCH_LOCKS[key]
        if refs <= 1:
            _DISPATCH_LOCKS.pop(key, None)
        else:
            _DISPATCH_LOCKS[key] = (lock, refs - 1)


def _log_dispatch_task(task: asyncio.Task[bool]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.error("doctor_dispatch_failed", error=str(exc), exc_info=exc)


def fire_dispatch(
    service: DoctorDispatchService, *, contact_id: int, send_id: int
) -> None:
    """Supervised fire-and-forget dispatch — strong-ref set + done-callback that
    logs doctor_dispatch_failed at ERROR (error topic). The lab tool never waits
    on doctor Telegram I/O (D2)."""
    task = asyncio.create_task(
        service.dispatch_one(contact_id=contact_id, send_id=send_id)
    )
    _DISPATCH_TASKS.add(task)
    task.add_done_callback(_DISPATCH_TASKS.discard)
    task.add_done_callback(_log_dispatch_task)


_FORWARD_TASKS: set[asyncio.Task[bool]] = set()


def _log_forward_task(task: asyncio.Task[bool]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.error("doctor_forward_failed", error=str(exc), exc_info=exc)


def fire_forward(
    service: DoctorDispatchService, *, contact_id: int, verdict_payload: dict[str, Any]
) -> None:
    """ф6 T8: supervised f&f donor-slice forward — mirrors `fire_dispatch`. The
    verdict sink never waits on doctor Telegram I/O; a failure logs
    doctor_forward_failed at ERROR (error topic)."""
    task = asyncio.create_task(
        service.forward_to_doctor(
            contact_id=contact_id, verdict_payload=verdict_payload
        )
    )
    _FORWARD_TASKS.add(task)
    task.add_done_callback(_FORWARD_TASKS.discard)
    task.add_done_callback(_log_forward_task)


async def drain_pending_dispatch_tasks() -> None:
    """Await the supervised f&f dispatch + forward tasks (E2E teardown §21)."""
    pending = _DISPATCH_TASKS | _FORWARD_TASKS
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)


class _SendContext(NamedTuple):
    """What the SENT_TO_LAB payload says about the round being dispatched."""

    is_retake: bool
    ordered_duty: DoctorLinkDuty | None


# The other side of a two-doctor conveyor — a top-up's package carries the
# conclusion of the doctor who has ALREADY ruled (C5). Also the runtime
# allow-list `_send_context` validates an `ordered_duty` string against.
_OTHER_DUTY: dict[DoctorLinkDuty, DoctorLinkDuty] = {
    "surrogate_verdict": "donor_verdict",
    "donor_verdict": "surrogate_verdict",
}


class QuestionPackage(NamedTuple):
    """What a doctor-bound QUESTION carries beside the card + passport (F2-68
    case-1). Both members empty = a girl with no workup, the original shape."""

    send_id: int | None
    supplement: str


class DoctorDispatchService:
    """Reads the girl, routes her to her doctor, writes the SENT_TO_DOCTOR mark."""

    __slots__ = ("_dispatcher", "_events", "_forward_pages", "_pool", "_row_pages")

    def __init__(self, pool: asyncpg.Pool, dispatcher: DoctorDispatcher) -> None:
        self._pool = pool
        self._dispatcher = dispatcher
        self._events = CandidateEventsRepository(pool)
        # F2-01 paging memory: the last reason each row/contact was paged for.
        # APP-scoped service → one instance per process; a restart loses it, so
        # at most ONE extra page per stuck row after a restart (accepted:
        # architecture.md allows lossy process-local caches).
        self._row_pages: dict[tuple[int, int], str] = {}
        self._forward_pages: dict[int, str] = {}

    def _page_row(
        self,
        pages: dict[_PageKey, str],
        key: _PageKey,
        event: str,
        *,
        reason: str,
        exc: bool = False,
        **fields: object,
    ) -> None:
        """F2-01 owner rule «а»: ONE page per stuck row — ERROR (page) on the
        0→1 transition or a CHANGED reason, INFO on every repeat (the
        conductor's `_log_runner_crash` precedent, topic_turns.py:505-519).
        Event names are analytics keys — unchanged; only the level policy is."""
        if pages.get(key) == reason:
            logger.info(event, reason=reason, exc_info=exc or None, **fields)
            return
        pages[key] = reason
        if exc:
            logger.exception(event, reason=reason, **fields)
        else:
            logger.error(event, reason=reason, **fields)

    async def dispatch_one(self, *, contact_id: int, send_id: int) -> bool:
        """True = SENT_TO_DOCTOR now exists (dispatched or already there).

        ф5а: the whole check→dispatch→insert body is serialized per
        (contact_id, send_id) so two concurrent triggers (the inline fire and the
        */5 sweep) can never both pass the pre-side-effect SELECT and double-post
        one girl to her doctor. The second trigger waits, then hits `_already_sent`
        → `doctor_dispatch_skipped_duplicate`. `_IN_FLIGHT_WINDOW` stays (it spares
        the sweep useless work); the lock is the correctness."""
        async with _dispatch_lock((contact_id, send_id)):
            return await self._dispatch_one_locked(
                contact_id=contact_id, send_id=send_id
            )

    async def _dispatch_one_locked(self, *, contact_id: int, send_id: int) -> bool:
        with bound_contextvars(flow_run_id=str(uuid4())):
            logger.info(
                "doctor_dispatch_started", contact_id=contact_id, send_id=send_id
            )
            # ф6 T8: the duplicate check is now duty-scoped, so it must know the
            # PRIMARY duty (from the girl's effective program) before it fires —
            # a donor-slice forward mark (duty=donor_verdict) must NOT suppress
            # this primary dispatch, and vice versa (GRILL-2).
            row = await self._pool.fetchrow(
                "SELECT name, program_type FROM call_bot.contacts WHERE id=$1",
                contact_id,
            )
            if row is None:
                self._page_row(
                    self._row_pages,
                    (contact_id, send_id),
                    "doctor_dispatch_failed",
                    reason="no_contact",
                    contact_id=contact_id,
                    send_id=send_id,
                )
                return False
            events = await self._events.get_for_contact(contact_id)
            program = compute_effective_program(row["program_type"], events)
            if program not in _VALID_PROGRAMS:
                self._page_row(
                    self._row_pages,
                    (contact_id, send_id),
                    "doctor_dispatch_failed",
                    reason="no_program",
                    contact_id=contact_id,
                    send_id=send_id,
                )
                return False
            # §4.7: the ORDER context wins over the program mapping — a top-up
            # the donor doctor ordered is his round even while her program still
            # routes to the 1st (grill G6).
            ctxt = await self._send_context(contact_id, send_id)
            expected_duty = ctxt.ordered_duty or duty_for_program(str(program))
            if await self._already_sent(contact_id, send_id, expected_duty):
                logger.info(
                    "doctor_dispatch_skipped_duplicate",
                    contact_id=contact_id,
                    send_id=send_id,
                )
                self._row_pages.pop((contact_id, send_id), None)  # re-arm
                return True
            manager = await self._manager_pseudonym(contact_id)
            # ф6 T9: a re-take send dispatches a SECONDARY round (imprint card,
            # reply chain, subset delivery). is_retake is written at send creation
            # (mcp_producer_tools.py) and survives reschedules.
            # C6: "secondary" is about the RECEIVING doctor — a transition top-up
            # is his FIRST look at her, exactly like the d1→d2 forward
            # (`_forward_locked` passes "primary" for the same reason). Without
            # this, `is_retake` (True for EVERY post-close send) would suppress
            # his anketa album and chain replies to a round he never had.
            round_kind: RoundKindLiteral = (
                "secondary"
                if ctxt.is_retake
                and await self._duty_seen_before(contact_id, expected_duty)
                else "primary"
            )
            supplement = None
            if ctxt.ordered_duty is not None:
                # C5: the package carries the conclusion of the doctor who has
                # ALREADY ruled — the other side. None → empty supplement.
                prior = await self._latest_verdict_payload(
                    contact_id, _OTHER_DUTY[ctxt.ordered_duty]
                )
                supplement = (
                    await self._build_supplement(prior) if prior is not None else None
                )
            try:
                result = await self._dispatcher.dispatch_case(
                    contact_id=contact_id,
                    program=cast(LabLinkProgram, program),
                    send_id=send_id,
                    girl_name=row["name"] or "",
                    manager=manager,
                    duty=ctxt.ordered_duty,  # None = route by program (today)
                    supplement=supplement,
                    round_kind=round_kind,
                )
            except DoctorNotConfiguredError:
                self._page_row(
                    self._row_pages,
                    (contact_id, send_id),
                    "doctor_dispatch_failed",
                    reason="not_configured",
                    contact_id=contact_id,
                    send_id=send_id,
                )
                return False
            await self._pool.execute(
                "INSERT INTO call_bot.candidate_events "
                "(contact_id, event_type, payload, created_by) VALUES ($1, $2, $3, 0)",
                contact_id,
                EventType.SENT_TO_DOCTOR.value,
                {
                    "send_id": send_id,
                    "case_id": result.case_id,
                    "doctor_id": result.doctor_id,
                    "round_no": result.round_no,
                    "round_kind": round_kind,
                    "duty": result.duty,
                    "slots": [
                        {"slot_id": sid, "label_ru": lbl} for sid, lbl in result.slots
                    ],
                },
            )
            logger.info(
                "doctor_dispatch_completed",
                contact_id=contact_id,
                send_id=send_id,
                case_id=result.case_id,
                duty=result.duty,
            )
            self._row_pages.pop((contact_id, send_id), None)  # re-arm
            return True

    async def run_sweep_once(self) -> int:
        """Re-dispatch every pending collected girl (ANALYSES_COLLECTED without a
        SENT_TO_DOCTOR). Skips rows younger than the in-flight window (the inline
        attempt owns them); a row stuck past _STALE_AFTER escalates
        `doctor_dispatch_stuck` at ERROR (error topic) — never a silent drop."""
        now = now_tashkent()
        logger.info("doctor_sweep_started")
        rows = await self._pool.fetch(_PENDING_SQL, now - _IN_FLIGHT_WINDOW)
        dispatched = 0
        for row in rows:
            contact_id = row["contact_id"]
            send_id = row["send_id"]
            collected_at = row["collected_at"]
            try:
                if await self.dispatch_one(contact_id=contact_id, send_id=send_id):
                    dispatched += 1
                    self._row_pages.pop((contact_id, send_id), None)  # re-arm
                elif now - collected_at > _STALE_AFTER:
                    self._page_row(
                        self._row_pages,
                        (contact_id, send_id),
                        "doctor_dispatch_stuck",
                        reason="stuck",
                        contact_id=contact_id,
                        send_id=send_id,
                        pending_for_s=int((now - collected_at).total_seconds()),
                    )
            except Exception as exc:
                self._page_row(
                    self._row_pages,
                    (contact_id, send_id),
                    "doctor_sweep_item_failed",
                    reason=type(exc).__name__,
                    exc=True,
                    contact_id=contact_id,
                    send_id=send_id,
                )
        # F2-01 re-arm: a row that LEFT the pending set forgets its page, so if
        # it ever sticks again it pages as a fresh 0→1 (owner: «или НОВАЯ
        # девушка застряла»).
        pending_keys = {(r["contact_id"], r["send_id"]) for r in rows}
        self._row_pages = {
            k: v for k, v in self._row_pages.items() if k in pending_keys
        }
        forwarded = await self._sweep_forwards(now)
        logger.info(
            "doctor_sweep_completed",
            dispatched=dispatched,
            forwarded=forwarded,
            pending=len(rows),
        )
        return dispatched

    async def _sweep_forwards(self, now: datetime) -> int:
        """The §4.1-5 belt for the automatic donor forward: any surrogate_donor
        girl with a d1 verdict of ANY kind (F2-68 case-4 — rejects included)
        and no newer donor_verdict dispatch. A row stuck past _STALE_AFTER
        escalates doctor_forward_stuck at ERROR (error topic)."""
        rows = await self._pool.fetch(_FORWARD_PENDING_SQL, now - _IN_FLIGHT_WINDOW)
        pending_ids = {r["contact_id"] for r in rows}
        self._forward_pages = {
            k: v for k, v in self._forward_pages.items() if k in pending_ids
        }
        forwarded = 0
        for row in rows:
            contact_id = row["contact_id"]
            verdict_at = row["verdict_at"]
            try:
                payload = await self._latest_verdict_payload(
                    contact_id, "surrogate_verdict"
                )
                if payload is None:
                    continue
                if await self.forward_to_doctor(
                    contact_id=contact_id, verdict_payload=payload
                ):
                    forwarded += 1
                    self._forward_pages.pop(contact_id, None)  # re-arm
                elif now - verdict_at > _STALE_AFTER:
                    self._page_row(
                        self._forward_pages,
                        contact_id,
                        "doctor_forward_stuck",
                        reason="stuck",
                        contact_id=contact_id,
                        pending_for_s=int((now - verdict_at).total_seconds()),
                    )
            except Exception as exc:
                self._page_row(
                    self._forward_pages,
                    contact_id,
                    "doctor_forward_sweep_item_failed",
                    reason=type(exc).__name__,
                    exc=True,
                    contact_id=contact_id,
                )
        return forwarded

    async def forward_to_doctor(
        self, *, contact_id: int, verdict_payload: dict[str, Any]
    ) -> bool:
        """Forward her case to the NEXT doctor — ALL of the cycle's submissions
        plus the prior verdict verbatim (fix-5 F2-68 case-3; was
        `forward_donor_slice`, which handed him only the donor slice).
        Serialized on the same (contact_id, send_id) lock as the primary dispatch;
        the donor-verdict mark is duty-scoped so it never collides with the
        primary's surrogate-verdict mark (GRILL-2)."""
        send_id = await self._pool.fetchval(
            "SELECT (payload->>'send_id')::bigint FROM call_bot.candidate_events "
            "WHERE contact_id=$1 AND event_type='sent_to_doctor' "
            "AND payload->>'duty'='surrogate_verdict' ORDER BY id DESC LIMIT 1",
            contact_id,
        )
        if send_id is None:
            self._page_row(
                self._forward_pages,
                contact_id,
                "doctor_forward_failed",
                reason="no_primary_send",
                contact_id=contact_id,
            )
            return False
        async with _dispatch_lock((contact_id, send_id)):
            return await self._forward_locked(
                contact_id=contact_id,
                send_id=send_id,
                verdict_payload=verdict_payload,
            )

    async def _forward_locked(
        self, *, contact_id: int, send_id: int, verdict_payload: dict[str, Any]
    ) -> bool:
        with bound_contextvars(flow_run_id=str(uuid4())):
            logger.info(
                "doctor_forward_started", contact_id=contact_id, send_id=send_id
            )
            if await self._already_sent(contact_id, send_id, "donor_verdict"):
                logger.info(
                    "doctor_forward_skipped_duplicate",
                    contact_id=contact_id,
                    send_id=send_id,
                )
                return True
            row = await self._pool.fetchrow(
                "SELECT name FROM call_bot.contacts WHERE id=$1", contact_id
            )
            if row is None:
                logger.error(
                    "doctor_forward_failed",
                    contact_id=contact_id,
                    send_id=send_id,
                    reason="no_contact",
                )
                return False
            supplement = await self._build_supplement(verdict_payload)
            manager = await self._manager_pseudonym(contact_id)
            try:
                result = await self._dispatcher.dispatch_case(
                    contact_id=contact_id,
                    # the forward only fires for сурмама+донор; program is unused
                    # for routing here (duty is passed explicitly below).
                    program="surrogate_donor",
                    send_id=send_id,
                    girl_name=row["name"] or "",
                    manager=manager,
                    duty="donor_verdict",
                    supplement=supplement,
                    round_kind="primary",
                )
            except DoctorNotConfiguredError:
                logger.error(
                    "doctor_forward_failed",
                    contact_id=contact_id,
                    send_id=send_id,
                    reason="not_configured",
                )
                return False
            await self._pool.execute(
                "INSERT INTO call_bot.candidate_events "
                "(contact_id, event_type, payload, created_by) VALUES ($1, $2, $3, 0)",
                contact_id,
                EventType.SENT_TO_DOCTOR.value,
                {
                    "send_id": send_id,
                    "case_id": result.case_id,
                    "doctor_id": result.doctor_id,
                    "round_no": result.round_no,
                    "round_kind": "primary",
                    "duty": "donor_verdict",
                    "slots": [
                        {"slot_id": sid, "label_ru": lbl} for sid, lbl in result.slots
                    ],
                },
            )
            logger.info(
                "doctor_forward_completed",
                contact_id=contact_id,
                send_id=send_id,
                case_id=result.case_id,
            )
            return True

    async def question_package(self, contact_id: int) -> QuestionPackage:
        """fix-5 F2-68 case-1: what a doctor-bound QUESTION carries beside the
        card + passport — `(send_id, supplement)`.

        `send_id` names the newest cycle whose lab set actually reached the
        clinic (a pending send has nothing to show yet); `supplement` is the
        prior doctor-1 conclusion verbatim, empty when he has not ruled. Both
        are empty for a girl with no workup, which is the original case-1
        package.

        The SAME two pieces case-3 forwards (`_forward_locked`) — one reader, so
        a scout ask and a decided transition can never diverge.
        """
        send_id: int | None = await self._pool.fetchval(
            "SELECT (payload->>'send_id')::bigint FROM call_bot.candidate_events "
            "WHERE contact_id=$1 AND event_type=$2 AND payload ? 'send_id' "
            "ORDER BY id DESC LIMIT 1",
            contact_id,
            EventType.ANALYSES_COLLECTED.value,
        )
        if send_id is None:
            return QuestionPackage(None, "")
        verdict = await self._latest_verdict_payload(contact_id, "surrogate_verdict")
        supplement = "" if verdict is None else await self._build_supplement(verdict)
        return QuestionPackage(send_id, supplement)

    async def _build_supplement(self, verdict_payload: dict[str, Any]) -> str:
        """The other doctor's «Заключение» text (§4.6-9) — his own words:
        motivation + the plan step texts (empty for a reject).

        primary-and-transition C4: the header names WHOSE conclusion this is,
        derived from the verdict's own `duty`. Every pre-existing caller passes a
        d1 payload, so today's «1-го врача» text is byte-identical."""
        doctor_id = verdict_payload.get("doctor_id")
        name = ""
        if doctor_id is not None:
            name = (
                await self._pool.fetchval(
                    "SELECT full_name FROM call_bot.doctor_partners WHERE id=$1",
                    doctor_id,
                )
                or ""
            )
        # F2-63: the header is code-authored HTML (the doctor NAME is DB text —
        # escape it); everything else is the doctor's own brain-relayed text and
        # passes the ONE converter, so no raw markdown reaches a person.
        duty = str(verdict_payload.get("duty", "surrogate_verdict"))
        which = "2-го" if duty == "donor_verdict" else "1-го"
        lines = [
            f"<b>🥼 Заключение {which} врача ({_html.escape(name)}):</b>",
            md_to_telegram_html(str(verdict_payload.get("motivation", ""))),
        ]
        for step in verdict_payload.get("plan") or []:
            if isinstance(step, dict) and str(step.get("text_ru", "")):
                lines.append(md_to_telegram_html(str(step["text_ru"])))
        return "\n".join(lines)

    async def _latest_verdict_payload(
        self, contact_id: int, duty: DoctorLinkDuty
    ) -> dict[str, Any] | None:
        """Her latest verdict from ONE side. C4/C5: a top-up carries the OTHER
        doctor's conclusion, so this can no longer be d1-only."""
        payload: dict[str, Any] | None = await self._pool.fetchval(
            "SELECT payload FROM call_bot.candidate_events "
            "WHERE contact_id=$1 AND event_type='doctor_verdict' "
            "AND payload->>'duty'=$2 ORDER BY id DESC LIMIT 1",
            contact_id,
            duty,
        )
        return payload

    async def _send_context(self, contact_id: int, send_id: int) -> _SendContext:
        """One read of the send's dispatch payload — the retake flag (ф6 T9) and
        the primary-and-transition §4.7 ordering stamp. An unknown duty string is
        dropped with a WARNING (never routed blind)."""
        row = await self._pool.fetchrow(
            "SELECT (payload->>'is_retake')::bool AS is_retake, "
            "payload->>'ordered_duty' AS ordered_duty "
            "FROM call_bot.candidate_events "
            "WHERE contact_id=$1 AND event_type='sent_to_lab' "
            "AND payload->>'send_id'=$2 ORDER BY id DESC LIMIT 1",
            contact_id,
            str(send_id),
        )
        if row is None:
            return _SendContext(is_retake=False, ordered_duty=None)
        raw = row["ordered_duty"]
        duty: DoctorLinkDuty | None = None
        if raw is not None:
            if raw in _OTHER_DUTY:
                duty = cast(DoctorLinkDuty, raw)
            else:
                logger.warning(
                    "doctor_dispatch_unknown_ordered_duty",
                    contact_id=contact_id,
                    send_id=send_id,
                    ordered_duty=str(raw),
                )
        return _SendContext(is_retake=bool(row["is_retake"]), ordered_duty=duty)

    async def _duty_seen_before(self, contact_id: int, duty: DoctorLinkDuty) -> bool:
        """Has she ever been dispatched to this duty? (`_already_sent` for THIS
        send has already answered False, so any hit is a PRIOR round.)"""
        row = await self._pool.fetchval(
            "SELECT id FROM call_bot.candidate_events "
            "WHERE contact_id=$1 AND event_type='sent_to_doctor' "
            "AND payload->>'duty' = $2 LIMIT 1",
            contact_id,
            duty,
        )
        return row is not None

    async def _already_sent(self, contact_id: int, send_id: int, duty: str) -> bool:
        row = await self._pool.fetchval(
            "SELECT id FROM call_bot.candidate_events "
            "WHERE contact_id=$1 AND event_type='sent_to_doctor' "
            "AND payload->>'send_id' = $2 AND payload->>'duty' = $3 LIMIT 1",
            contact_id,
            str(send_id),
            duty,
        )
        return row is not None

    async def _manager_pseudonym(self, contact_id: int) -> str | None:
        pseudonym: str | None = await self._pool.fetchval(
            """
            SELECT m.pseudonym
            FROM call_bot.contacts c
            JOIN call_bot.managers m ON m.telegram_id = c.assigned_to
            WHERE c.id = $1
            """,
            contact_id,
        )
        return pseudonym
