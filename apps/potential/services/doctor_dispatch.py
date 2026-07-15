"""DoctorDispatchService — the potential-side trigger of the doctor conveyor.

When a girl's lab work reads «собрано» the sink fires this (supervised f&f, D2 —
the lab tool never waits on doctor Telegram I/O). It reads the girl + her
effective program, dispatches through the `DoctorDispatcher` port, and writes the
`SENT_TO_DOCTOR` commit mark. The `_already_sent` SELECT-then-skip suppresses
duplicates under NORMAL sequencing (a completed dispatch is never redone); it is
NOT atomic, so genuine retry-safety against concurrency is the accepted
at-least-once trade-off (§4.5), narrowed by the sweep's `_IN_FLIGHT_WINDOW`. A
registry mis-seed / missing program returns False without writing — the sweep
(T15) retries + escalates so no girl is ever lost.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import cast
from uuid import uuid4

import asyncpg
import structlog
from structlog.contextvars import bound_contextvars

from apps.potential.models.enums import EventType
from apps.potential.repositories.candidate_events_repo import (
    CandidateEventsRepository,
)
from apps.potential.services.track_state.effective_program import (
    compute_effective_program,
)
from libs.core.timezone import now_tashkent
from libs.doctor_link import DoctorDispatcher, DoctorNotConfiguredError
from libs.lab_link import LabLinkProgram

logger = structlog.get_logger(__name__)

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


async def drain_pending_dispatch_tasks() -> None:
    """Await the supervised f&f dispatch tasks (E2E teardown — testing.md §21)."""
    if _DISPATCH_TASKS:
        await asyncio.gather(*_DISPATCH_TASKS, return_exceptions=True)


class DoctorDispatchService:
    """Reads the girl, routes her to her doctor, writes the SENT_TO_DOCTOR mark."""

    __slots__ = ("_dispatcher", "_events", "_pool")

    def __init__(self, pool: asyncpg.Pool, dispatcher: DoctorDispatcher) -> None:
        self._pool = pool
        self._dispatcher = dispatcher
        self._events = CandidateEventsRepository(pool)

    async def dispatch_one(self, *, contact_id: int, send_id: int) -> bool:
        """True = SENT_TO_DOCTOR now exists (dispatched or already there).

        ф5а: the whole check→dispatch→insert body is serialized per
        (contact_id, send_id) so two concurrent triggers (the inline fire and the
        */5 sweep) can never both pass the pre-side-effect SELECT and double-post
        one girl to her doctor. The second trigger waits, then hits `_already_sent`
        → `doctor_dispatch_skipped_duplicate`. `_IN_FLIGHT_WINDOW` stays (it spares
        the sweep useless work); the lock is the correctness."""
        key = (contact_id, send_id)
        # No await between the read and the write-back — the single-threaded
        # loop makes the refcount bump atomic.
        lock, refs = _DISPATCH_LOCKS.get(key, (asyncio.Lock(), 0))
        _DISPATCH_LOCKS[key] = (lock, refs + 1)
        try:
            async with lock:
                return await self._dispatch_one_locked(
                    contact_id=contact_id, send_id=send_id
                )
        finally:
            lock, refs = _DISPATCH_LOCKS[key]
            if refs <= 1:
                _DISPATCH_LOCKS.pop(key, None)
            else:
                _DISPATCH_LOCKS[key] = (lock, refs - 1)

    async def _dispatch_one_locked(self, *, contact_id: int, send_id: int) -> bool:
        with bound_contextvars(flow_run_id=str(uuid4())):
            logger.info(
                "doctor_dispatch_started", contact_id=contact_id, send_id=send_id
            )
            if await self._already_sent(contact_id, send_id):
                logger.info(
                    "doctor_dispatch_skipped_duplicate",
                    contact_id=contact_id,
                    send_id=send_id,
                )
                return True
            row = await self._pool.fetchrow(
                "SELECT name, program_type FROM call_bot.contacts WHERE id=$1",
                contact_id,
            )
            if row is None:
                logger.error(
                    "doctor_dispatch_failed",
                    contact_id=contact_id,
                    send_id=send_id,
                    reason="no_contact",
                )
                return False
            events = await self._events.get_for_contact(contact_id)
            program = compute_effective_program(row["program_type"], events)
            if program not in _VALID_PROGRAMS:
                logger.error(
                    "doctor_dispatch_failed",
                    contact_id=contact_id,
                    send_id=send_id,
                    reason="no_program",
                )
                return False
            manager = await self._manager_pseudonym(contact_id)
            try:
                result = await self._dispatcher.dispatch_case(
                    contact_id=contact_id,
                    program=cast(LabLinkProgram, program),
                    send_id=send_id,
                    girl_name=row["name"] or "",
                    manager=manager,
                )
            except DoctorNotConfiguredError:
                logger.error(
                    "doctor_dispatch_failed",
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
                elif now - collected_at > _STALE_AFTER:
                    logger.error(
                        "doctor_dispatch_stuck",
                        contact_id=contact_id,
                        send_id=send_id,
                        pending_for_s=int((now - collected_at).total_seconds()),
                    )
            except Exception:
                logger.exception(
                    "doctor_sweep_item_failed",
                    contact_id=contact_id,
                    send_id=send_id,
                )
        logger.info("doctor_sweep_completed", dispatched=dispatched, pending=len(rows))
        return dispatched

    async def _already_sent(self, contact_id: int, send_id: int) -> bool:
        row = await self._pool.fetchval(
            "SELECT id FROM call_bot.candidate_events "
            "WHERE contact_id=$1 AND event_type='sent_to_doctor' "
            "AND payload->>'send_id' = $2 LIMIT 1",
            contact_id,
            str(send_id),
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
