"""LabRepository — call_bot.lab_sends / lab_events access (asyncpg).

The DB is the source of truth for the lab board; the Telegram topic is a
disposable rendering. Multi-statement writes (row UPDATE + event INSERT) run in
one transaction so a send's status and its event log never diverge. The JSONB
codec is registered per-connection (libs/providers/infra._init_connection), so
dict payloads pass through without manual json.dumps.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal

import asyncpg
import structlog

from apps.lab.models.duplicate import ForeignDuplicate
from apps.lab.models.enums import LabEventType, LabSendStatus
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import LabSnapshot
from libs.models.enums import FileKind
from libs.topics.topic_service import FileRef

logger = structlog.get_logger(__name__)

# One appended lab event: (type, jsonb payload, created_by telegram_id | None).
type LabEventRow = tuple[LabEventType, dict[str, Any], int | None]


@dataclass(frozen=True, slots=True)
class OverdueTopicRow:
    """A send with a live topic that is idle past the cutoff — sweep candidate.

    `last_activity_at` rides along because the 12h open-round test moved out of
    the SQL cutoff and into the source's Python arm (lab-one §4.1)."""

    id: int
    lab_id: int
    topic_thread_id: int
    last_activity_at: datetime


@dataclass(frozen=True, slots=True)
class PendingSurfaceRow:
    """A send whose board card never posted — F2-29 watchman sweep candidate."""

    id: int
    lab_id: int
    created_at: datetime


# Closed sets threaded through the whole intake write path (H4: the drift IS the
# type check). A row is born 'processing' (attempt-0, in-flight), re-armed to
# 'queued' on a failed run, and closed 'done'/'dead' (fix-2 §4.11б).
type QueueStatus = Literal["queued", "processing", "done", "dead"]
type QueueCategory = Literal["transient", "credit_limit"]
# FileKind is NOT re-declared here: it has ONE home, `libs.models.enums`. The
# local twin alias (identical members, different order) was a `### dry` row.


@dataclass(frozen=True, slots=True)
class QueueRow:
    """A claimed intake-queue row the poller re-runs (Tasks 8/16)."""

    id: int
    send_id: int
    file_id: str
    file_kind: FileKind
    thread_id: int
    reply_message_id: int | None  # NULL until the placeholder posts (fix-1 D)
    attempts: int
    category: QueueCategory
    status: QueueStatus
    next_attempt_at: datetime
    source_message_id: int | None = None  # the file's tg message id (f8c row 24)


class LabRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def create_send(
        self,
        *,
        lab_id: int,
        program: str,
        passport_file_id: str,
        contact_id: int | None = None,
        appointment_date: date | None = None,
    ) -> int:
        """INSERT a send (status announced) + its `announced` event, atomically."""
        async with self._pool.acquire() as conn, conn.transaction():
            send_id: int = await conn.fetchval(
                """
                INSERT INTO call_bot.lab_sends
                    (lab_id, program, passport_file_id, contact_id,
                     appointment_date)
                VALUES ($1, $2, $3, $4, $5) RETURNING id
                """,
                lab_id,
                program,
                passport_file_id,
                contact_id,
                appointment_date,
            )
            await self._insert_event(
                conn,
                send_id=send_id,
                event_type=LabEventType.ANNOUNCED,
                created_by=None,
            )
        logger.info("lab_send_row_created", send_id=send_id, lab_id=lab_id)
        return send_id

    async def get(self, send_id: int) -> LabSend | None:
        row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.lab_sends WHERE id=$1", send_id
        )
        return LabSend.model_validate(dict(row)) if row is not None else None

    async def set_board_message_id(self, send_id: int, message_id: int) -> None:
        await self._pool.execute(
            "UPDATE call_bot.lab_sends SET board_message_id=$2 WHERE id=$1",
            send_id,
            message_id,
        )

    async def mark_came(self, send_id: int, *, created_by: int) -> None:
        await self._transition(
            send_id,
            status=LabSendStatus.ARRIVED,
            event=LabEventType.CAME,
            created_by=created_by,
        )

    async def mark_no_show(self, send_id: int, *, created_by: int) -> None:
        await self._transition(
            send_id,
            status=LabSendStatus.NO_SHOW,
            event=LabEventType.NO_SHOW,
            created_by=created_by,
        )

    async def mark_cancelled(
        self, send_id: int, *, reason: str, created_by: int
    ) -> None:
        """1d №6: status→cancelled + the reasoned audit row, ONE txn (the
        shipped _transition pattern with a payload)."""
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE call_bot.lab_sends "
                "SET status=$2, last_activity_at=now() WHERE id=$1",
                send_id,
                LabSendStatus.CANCELLED.value,
            )
            await self._insert_event(
                conn,
                send_id=send_id,
                event_type=LabEventType.CANCELLED,
                created_by=created_by,
                payload={"reason": reason},
            )

    async def set_topic_thread(
        self, send_id: int, thread_id: int, *, restored: bool, created_by: int
    ) -> None:
        event = LabEventType.TOPIC_RESTORED if restored else LabEventType.TOPIC_CREATED
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE call_bot.lab_sends "
                "SET topic_thread_id=$2, last_activity_at=now() WHERE id=$1",
                send_id,
                thread_id,
            )
            await self._insert_event(
                conn, send_id=send_id, event_type=event, created_by=created_by
            )

    async def set_program(self, send_id: int, program: str) -> None:
        """primary-and-transition §4.4: her program changed while the panel was
        still empty — the send follows
        it (the panel snapshot is re-cut by the caller in the same step)."""
        await self._pool.execute(
            "UPDATE call_bot.lab_sends "
            "SET program=$2, last_activity_at=now() WHERE id=$1",
            send_id,
            program,
        )

    async def touch_activity(self, send_id: int) -> None:
        await self._pool.execute(
            "UPDATE call_bot.lab_sends SET last_activity_at=now() WHERE id=$1", send_id
        )

    async def has_event(self, send_id: int, event_type: LabEventType) -> bool:
        return bool(
            await self._pool.fetchval(
                "SELECT EXISTS(SELECT 1 FROM call_bot.lab_events "
                "WHERE send_id=$1 AND event_type=$2)",
                send_id,
                event_type.value,
            )
        )

    async def closed_at(self, send_id: int) -> datetime | None:
        """The terminal event's timestamp for a NO_SHOW/CANCELLED send (F2-34
        доп: the closed card shows the CLOSE date, not the send date)."""
        created_at: datetime | None = await self._pool.fetchval(
            "SELECT created_at FROM call_bot.lab_events "
            "WHERE send_id=$1 AND event_type IN ('no_show', 'cancelled') "
            "ORDER BY id DESC LIMIT 1",
            send_id,
        )
        return created_at

    async def closing_event_at(self, send_id: int) -> datetime | None:
        """The NEWEST closing event's created_at — COLLECTED / CANCELLED /
        NO_SHOW — or None while the round is open. The lab-one §4.1 `closed_at`
        the deletion clock counts its 48h hygiene ceiling from.

        Deliberately a DIFFERENT set from `closed_at` above, which answers the
        CARD header's question («which day did this send close WITHOUT a
        collection?») and therefore must not see `collected`. Rides the shipped
        `(send_id, created_at)` index, like `came_at`."""
        created_at: datetime | None = await self._pool.fetchval(
            "SELECT created_at FROM call_bot.lab_events "
            "WHERE send_id=$1 AND event_type IN ('collected', 'cancelled', 'no_show') "
            "ORDER BY id DESC LIMIT 1",
            send_id,
        )
        return created_at

    async def adopt_surfaces(self, old_send_id: int, new_send_id: int) -> None:
        """A reschedule hands the card, the topic and the pinned header from the
        closed round to its replacement (queue §9a iii, C7).

        ONE transaction, and no event: nothing was created or restored — the
        SAME surfaces changed owner. The old row is emptied in the same step,
        because two live sends pointing at one message id is exactly what makes
        a later repaint land on the wrong card.

        These are the BACKWARDS-READ columns (mig lab/012); the per-room rows in
        `room_send_surfaces` move through `LabRoomsRepository.transfer_surfaces`,
        which the same caller runs beside this one."""
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                """
                UPDATE call_bot.lab_sends AS fresh
                SET topic_thread_id = old.topic_thread_id,
                    board_message_id = old.board_message_id,
                    snapshot = jsonb_set(
                        fresh.snapshot,
                        '{header_message_id}',
                        COALESCE(old.snapshot -> 'header_message_id', 'null'::jsonb)
                    ),
                    last_activity_at = now()
                FROM call_bot.lab_sends AS old
                WHERE fresh.id = $2 AND old.id = $1
                """,
                old_send_id,
                new_send_id,
            )
            await conn.execute(
                """
                UPDATE call_bot.lab_sends
                SET topic_thread_id = NULL,
                    board_message_id = NULL,
                    snapshot = jsonb_set(
                        snapshot, '{header_message_id}', 'null'::jsonb
                    )
                WHERE id = $1
                """,
                old_send_id,
            )

    async def came_at(self, send_id: int) -> datetime | None:
        """The CAME event's timestamp (fix-3 §4.10): from her arrival the card
        header shows the day she CAME, not the day she was expected. Derived
        from `lab_events` — `mark_came` already writes the row, so no column."""
        created_at: datetime | None = await self._pool.fetchval(
            "SELECT created_at FROM call_bot.lab_events "
            "WHERE send_id=$1 AND event_type='came' "
            "ORDER BY id DESC LIMIT 1",
            send_id,
        )
        return created_at

    async def passport_files(self, send_id: int) -> list[FileRef]:
        """Files to re-post on rebuild (LAB1: just the passport photo)."""
        row = await self._pool.fetchrow(
            "SELECT passport_file_id FROM call_bot.lab_sends WHERE id=$1", send_id
        )
        if row is None:
            return []
        return [FileRef(file_id=row["passport_file_id"], kind="photo", caption="")]

    async def overdue_topics(
        self, quiet_cutoff: datetime, ceiling_cutoff: datetime
    ) -> list[OverdueTopicRow]:
        """Sweep CANDIDATES: sends with a live topic that are either quiet since
        before `quiet_cutoff`, or closed since before `ceiling_cutoff`.

        A SUPERSET for both lab-one §4.1 clocks — `LabOverdueTopicSource` makes
        the actual per-row decision. The closed arm cannot be folded into the
        quiet cutoff: a round closed 49h ago whose topic got a message an hour
        ago must still hit the 48h hygiene ceiling (Clarify C12).

        `status <> 'no_show'` is deliberately GONE (lab-one §4.1): it was only
        correct while `mark_no_show` deleted the topic itself, and from now on a
        no-show topic keeps its 🔴 tail and needs this sweeper like any other."""
        rows = await self._pool.fetch(
            """
            SELECT id, lab_id, topic_thread_id, last_activity_at
            FROM call_bot.lab_sends s
            WHERE topic_thread_id IS NOT NULL
              AND (
                s.last_activity_at <= $1
                OR EXISTS (
                  SELECT 1 FROM call_bot.lab_events e
                  WHERE e.send_id = s.id
                    AND e.event_type IN ('collected', 'cancelled', 'no_show')
                    AND e.created_at <= $2
                )
              )
            ORDER BY id
            """,
            quiet_cutoff,
            ceiling_cutoff,
        )
        return [
            OverdueTopicRow(
                id=r["id"],
                lab_id=r["lab_id"],
                topic_thread_id=r["topic_thread_id"],
                last_activity_at=r["last_activity_at"],
            )
            for r in rows
        ]

    async def pending_surface_sends(self, cutoff: datetime) -> list[PendingSurfaceRow]:
        """F2-29: sends whose board card never posted (Clarify 4 — post-F2-32 the
        topic is never part of the required surface, only the board card is)."""
        rows = await self._pool.fetch(
            "SELECT id, lab_id, created_at FROM call_bot.lab_sends "
            "WHERE board_message_id IS NULL AND created_at <= $1 ORDER BY id",
            cutoff,
        )
        return [
            PendingSurfaceRow(
                id=r["id"], lab_id=r["lab_id"], created_at=r["created_at"]
            )
            for r in rows
        ]

    async def pending_anchor_sends(self, cutoff: datetime) -> list[PendingSurfaceRow]:
        """fix-3 §4.16: topics the press BOUND whose anchor card never landed.

        The anchor's id lives in the snapshot jsonb (`header_message_id`), so
        the predicate reads it there; a terminal send is skipped — nobody pins
        a card into a topic that is already being swept."""
        rows = await self._pool.fetch(
            "SELECT id, lab_id, created_at FROM call_bot.lab_sends "
            "WHERE topic_thread_id IS NOT NULL "
            "AND snapshot->>'header_message_id' IS NULL "
            "AND status IN ('announced', 'arrived') "
            "AND created_at <= $1 ORDER BY id",
            cutoff,
        )
        return [
            PendingSurfaceRow(
                id=r["id"], lab_id=r["lab_id"], created_at=r["created_at"]
            )
            for r in rows
        ]

    async def mark_topic_swept(self, send_id: int) -> None:
        """NULL the thread + append `topic_deleted` (the sweep write-port target)."""
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE call_bot.lab_sends SET topic_thread_id=NULL WHERE id=$1",
                send_id,
            )
            await self._insert_event(
                conn,
                send_id=send_id,
                event_type=LabEventType.TOPIC_DELETED,
                created_by=None,
            )

    async def manager_pseudonym(self, send_id: int) -> str | None:
        """The pseudonym of the manager who owns this send's girl, for the topic
        title (design §4.12). `contact_id IS NULL` (pre-1c send) or an unassigned
        girl → None (the title drops the `(Manager)` part)."""
        pseudonym: str | None = await self._pool.fetchval(
            """
            SELECT m.pseudonym
            FROM call_bot.lab_sends s
            JOIN call_bot.contacts c ON c.id = s.contact_id
            JOIN call_bot.managers m ON m.telegram_id = c.assigned_to
            WHERE s.id = $1
            """,
            send_id,
        )
        return pseudonym

    async def contact_dob(self, send_id: int) -> date | None:
        """Her passport birthdate, read FRESH at match time (design §2.1).

        Deliberately NOT copied into the snapshot: a passport DOB corrected by the
        manager mid-send must heal the gate immediately, and the only identity event
        mirrored to the lab today is `contact_reassigned`. NULL contact_id (pre-1c
        send) or an unset column → None, which the matcher reads as «no reference»
        and falls back to today's name-only rule. Plain SQL into
        `call_bot.contacts` — the module's own precedent (`manager_pseudonym`),
        never a cross-project import."""
        dob: date | None = await self._pool.fetchval(
            """
            SELECT c.date_of_birth
            FROM call_bot.lab_sends s
            JOIN call_bot.contacts c ON c.id = s.contact_id
            WHERE s.id = $1
            """,
            send_id,
        )
        return dob

    async def arrived_sibling_names(self, send_id: int) -> list[str]:
        """Passport names of OTHER sends of the SAME lab that are `arrived`.

        ARRIVED only — the owner's scope ruling (design §2.4): the mix-up question
        must be answerable («she is here today, arrival pressed»). Covered by
        `idx_lab_sends_lab`; a lab has a handful of live sends. `ORDER BY o.id`
        makes the belt's «first hit» deterministic rather than the planner's
        choice — a matcher test depends on it."""
        rows = await self._pool.fetch(
            """
            SELECT o.snapshot->>'passport_name' AS passport_name
            FROM call_bot.lab_sends s
            JOIN call_bot.lab_sends o
              ON o.lab_id = s.lab_id AND o.id <> s.id AND o.status = 'arrived'
            WHERE s.id = $1
              AND o.snapshot->>'passport_name' IS NOT NULL
            ORDER BY o.id
            """,
            send_id,
        )
        return [r["passport_name"] for r in rows]

    async def foreign_slotted_contact(
        self, *, content_hash: str, exclude_contact_id: int
    ) -> ForeignDuplicate | None:
        """fix-2b §4.3 anti-fraud authority: has a byte-identical file (same
        content_hash, ANY telegram_file_id) been SLOTTED as an analysis for a
        DIFFERENT girl? Authority = lab_events(analysis_slotted) joined to the
        send's contact — NEVER files.contact_id (fork 2: a wrongly-attached
        and rejected file must not poison its true owner). Newest hit wins.
        The contacts JOIN is plain SQL into call_bot.contacts (no cross-project
        import). Query repeats the idx_lab_events_slotted_file_id expression."""
        row = await self._pool.fetchrow(
            """
            SELECT ls.contact_id, c.name
            FROM call_bot.files f_sib
            JOIN call_bot.lab_events le
              ON le.event_type = 'analysis_slotted'
             AND le.payload->>'file_id' = f_sib.telegram_file_id
            JOIN call_bot.lab_sends ls ON ls.id = le.send_id
            JOIN call_bot.contacts c ON c.id = ls.contact_id
            WHERE f_sib.content_hash = $1
              AND f_sib.telegram_file_id IS NOT NULL
              AND ls.contact_id IS NOT NULL
              AND ls.contact_id <> $2
            ORDER BY le.id DESC
            LIMIT 1
            """,
            content_hash,
            exclude_contact_id,
        )
        if row is None:
            return None
        return ForeignDuplicate(
            contact_id=row["contact_id"], display_name=row["name"] or "—"
        )

    async def by_thread(self, thread_id: int) -> LabSend | None:
        """Reverse lookup a live send by its bound topic thread (the intake seam)."""
        row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.lab_sends WHERE topic_thread_id=$1", thread_id
        )
        return LabSend.model_validate(dict(row)) if row is not None else None

    async def set_snapshot(self, send_id: int, snapshot: LabSnapshot) -> None:
        """Overwrite the typed snapshot (1-statement UPDATE — the create-time seed)."""
        await self._pool.execute(
            "UPDATE call_bot.lab_sends SET snapshot=$2 WHERE id=$1",
            send_id,
            snapshot.model_dump(mode="json"),
        )

    async def set_header_message_id(self, send_id: int, message_id: int) -> None:
        """Surgically set ONE snapshot key (jsonb_set) — never clobbers slots a
        concurrent file's fill just wrote (the header is posted once)."""
        await self._pool.execute(
            "UPDATE call_bot.lab_sends "
            "SET snapshot = jsonb_set(snapshot, '{header_message_id}', "
            "to_jsonb($2::bigint)) WHERE id=$1",
            send_id,
            message_id,
        )

    async def read_snapshot(self, send_id: int) -> LabSnapshot:
        """Validate the typed snapshot off the jsonb column (DB = source of truth)."""
        row = await self._pool.fetchrow(
            "SELECT snapshot FROM call_bot.lab_sends WHERE id=$1", send_id
        )
        if row is None:
            msg = f"lab_send {send_id} not found"
            raise ValueError(msg)
        return LabSnapshot.model_validate(row["snapshot"])

    async def apply_to_snapshot(
        self,
        send_id: int,
        mutate: Callable[[LabSnapshot], tuple[LabSnapshot, list[LabEventRow]]],
    ) -> LabSnapshot:
        """Atomic read-modify-write in ONE txn: take the row's `FOR UPDATE` lock,
        read the CURRENT snapshot UNDER that lock, let `mutate` compute the new
        snapshot + events, then persist both. Reading under the same lock that gates
        the write is what serializes concurrent fills on the same send —
        a stale read can no longer clobber a fill another file just made. `mutate`
        MUST be pure (no I/O — it runs inside the open transaction)."""
        async with self._pool.acquire() as conn, conn.transaction():
            row = await conn.fetchrow(
                "SELECT snapshot FROM call_bot.lab_sends WHERE id=$1 FOR UPDATE",
                send_id,
            )
            if row is None:
                msg = f"lab_send {send_id} not found"
                raise ValueError(msg)
            new_snapshot, events = mutate(LabSnapshot.model_validate(row["snapshot"]))
            await conn.execute(
                "UPDATE call_bot.lab_sends "
                "SET snapshot=$2, last_activity_at=now() WHERE id=$1",
                send_id,
                new_snapshot.model_dump(mode="json"),
            )
            for event_type, payload, created_by in events:
                await self._insert_event(
                    conn,
                    send_id=send_id,
                    event_type=event_type,
                    created_by=created_by,
                    payload=payload,
                )
        return new_snapshot

    async def enqueue(
        self,
        *,
        send_id: int,
        file_id: str,
        file_kind: FileKind,
        thread_id: int,
        category: QueueCategory,
        next_attempt_at: datetime | None = None,
        status: QueueStatus = "queued",
        source_message_id: int | None = None,
    ) -> int:
        """Insert the file's queue-journal row (fix-2 §4.11б: created FIRST OF ALL,
        before download, born 'processing' with next_attempt_at = the crash
        deadline — a crash anywhere later means the poller reclaims the file).
        `reply_message_id` is born NULL — no reply exists at journal time (f8c
        row 24: the outcome reply is posted AFTER processing) — and is filled by
        `set_queue_reply`. `source_message_id` is the file's tg message id, kept
        so the poller can anchor the outcome reply after a restart. Returns the
        queue row id."""
        queue_id: int = await self._pool.fetchval(
            """
            INSERT INTO call_bot.lab_intake_queue
                (send_id, file_id, file_kind, thread_id,
                 category, next_attempt_at, status, source_message_id)
            VALUES ($1, $2, $3, $4, $5, COALESCE($6, now()), $7, $8)
            RETURNING id
            """,
            send_id,
            file_id,
            file_kind,
            thread_id,
            category,
            next_attempt_at,
            status,
            source_message_id,
        )
        return queue_id

    async def set_queue_reply(self, queue_id: int, reply_message_id: int) -> None:
        """Fill the reply anchor once the placeholder message id is known."""
        await self._pool.execute(
            "UPDATE call_bot.lab_intake_queue SET reply_message_id=$2 WHERE id=$1",
            queue_id,
            reply_message_id,
        )

    async def redue(
        self, queue_id: int, *, next_attempt_at: datetime, category: QueueCategory
    ) -> None:
        """Re-arm the existing journal row after a failed run — flips a born-
        'processing' row back to 'queued' so the poller re-claims it (fix-2 §4.11б
        J1). The journal never gets a second row for the same file."""
        await self._pool.execute(
            "UPDATE call_bot.lab_intake_queue "
            "SET next_attempt_at=$2, category=$3, status='queued' WHERE id=$1",
            queue_id,
            next_attempt_at,
            category,
        )

    async def claim_due(self, *, now: datetime, limit: int = 5) -> list[QueueRow]:
        """Due rows — both 'queued' (parked) and 'processing' (in-flight past its
        crash deadline, fix-2 §4.11б) — skipping rows another poller already holds."""
        rows = await self._pool.fetch(
            """
            SELECT id, send_id, file_id, file_kind, thread_id,
                   reply_message_id, attempts, category, status, next_attempt_at,
                   source_message_id
            FROM call_bot.lab_intake_queue
            WHERE status IN ('queued', 'processing') AND next_attempt_at <= $1
            ORDER BY next_attempt_at
            LIMIT $2
            FOR UPDATE SKIP LOCKED
            """,
            now,
            limit,
        )
        return [QueueRow(**dict(r)) for r in rows]

    async def bump_attempt(self, queue_id: int, next_attempt_at: datetime) -> None:
        # Normalize status→'queued' (like redue): a born-'processing' attempt-0 row
        # reclaimed once is now a plain parked retry, so it must NOT keep re-entering
        # the poller's "rescued" branch each cycle with an ever-growing overdue_s
        # (code-review #3 — metrics accuracy; the retry itself was already correct).
        await self._pool.execute(
            "UPDATE call_bot.lab_intake_queue "
            "SET attempts=attempts+1, next_attempt_at=$2, status='queued' WHERE id=$1",
            queue_id,
            next_attempt_at,
        )

    async def refresh_processing_deadline(
        self, queue_id: int, *, next_attempt_at: datetime
    ) -> bool:
        """CAS: re-arm the crash deadline of a still-unclaimed attempt-0
        'processing' row (the burst collector journals a drop at ARRIVAL, so a
        long pack's tail row may near its deadline while still buffered — the
        flush re-arms it right before running the file). Returns False when the
        poller already claimed the row (attempts bumped / status changed) — the
        caller must then SKIP the file: exactly one of {flush, poller} runs it."""
        row = await self._pool.fetchval(
            "UPDATE call_bot.lab_intake_queue SET next_attempt_at=$2 "
            "WHERE id=$1 AND status='processing' AND attempts=0 RETURNING id",
            queue_id,
            next_attempt_at,
        )
        return row is not None

    async def mark_done(self, queue_id: int) -> None:
        await self._pool.execute(
            "UPDATE call_bot.lab_intake_queue SET status='done' WHERE id=$1", queue_id
        )

    async def mark_dead(self, queue_id: int) -> None:
        await self._pool.execute(
            "UPDATE call_bot.lab_intake_queue SET status='dead' WHERE id=$1", queue_id
        )

    async def _transition(
        self,
        send_id: int,
        *,
        status: LabSendStatus,
        event: LabEventType,
        created_by: int,
    ) -> None:
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE call_bot.lab_sends "
                "SET status=$2, last_activity_at=now() WHERE id=$1",
                send_id,
                status.value,
            )
            await self._insert_event(
                conn, send_id=send_id, event_type=event, created_by=created_by
            )

    @staticmethod
    async def _insert_event(
        conn: asyncpg.Connection,
        *,
        send_id: int,
        event_type: LabEventType,
        created_by: int | None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        await conn.execute(
            """
            INSERT INTO call_bot.lab_events (send_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            """,
            send_id,
            event_type.value,
            payload or {},
            created_by,
        )
