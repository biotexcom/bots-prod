"""DoctorCaseRepository — the doctor_cases / doctor_case_events work pair.

The DB is the source of truth; the personal topic is a disposable rendering.
`apply_to_snapshot` is the atomic read-modify-write choke point (row `FOR UPDATE`
lock, read under the lock, mutate purely, persist) so two concurrent delivery
rounds can never clobber one another's file ordinals. Events go through
`insert_event`, kept separate from snapshot writes (the mutate is pure).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import asyncpg

from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorCaseEventType
from apps.doctor.models.snapshot import DoctorCaseSnapshot


@dataclass(frozen=True, slots=True)
class DoctorOverdueRow:
    """A case with a live topic idle past the cutoff — a sweep candidate."""

    case_id: int
    doctor_id: int
    topic_thread_id: int


@dataclass(frozen=True, slots=True)
class CommittedVerdict:
    """The doctor-side mirror of a recorded verdict (ф5) — what a rebuilt topic
    re-posts. The candidate event lives across the app boundary, so the case
    event carries everything the surface needs to heal itself."""

    round_no: int
    kind: str
    text: str
    tail: str
    glyphs: str
    # fix-4 F2-60: the card status line needs to know whether treatment came
    # with an `approved`. Additive payload keys (database.md §20); an event
    # written before fix-4 carries neither, so both are read back off `glyphs`,
    # which has encoded exactly these two flags since ф5 (`verdict_glyphs`).
    has_treatment: bool = False
    has_analyses: bool = False


def _committed_from_payload(p: dict[str, Any]) -> CommittedVerdict:
    """Read one VERDICT_COMMITTED payload — the ONE place the event's jsonb
    shape is decoded, so a new key lands in every reader at once.

    `has_treatment`/`has_analyses` arrived with fix-4 (F2-60): an event written
    before it carries neither key, and the flags are recovered from `glyphs` —
    ф5's `verdict_glyphs` has always spelled treatment 🤒 and analyses 🧪 there
    (database.md §20: read BOTH the old and the new shape)."""
    glyphs = str(p.get("glyphs", ""))
    return CommittedVerdict(
        round_no=int(p.get("round_no", 0)),
        kind=str(p.get("kind", "")),
        text=str(p.get("text", "")),
        tail=str(p.get("tail", "")),
        glyphs=glyphs,
        has_treatment=bool(p.get("has_treatment", "🤒" in glyphs)),
        has_analyses=bool(p.get("has_analyses", "🧪" in glyphs)),
    )


def _case_from_row(row: asyncpg.Record) -> DoctorCase:
    return DoctorCase(
        id=row["id"],
        contact_id=row["contact_id"],
        doctor_id=row["doctor_id"],
        topic_thread_id=row["topic_thread_id"],
        pending_question=row["pending_question"],
        last_activity_at=row["last_activity_at"],
        group_db_id=row["group_db_id"],
    )


class DoctorCaseRepository:
    """Pool-only access to one girl's case with one doctor + its event log."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def get_or_create(
        self, *, contact_id: int, doctor_id: int, group_db_id: int | None
    ) -> DoctorCase:
        """Idempotent by the (contact_id, doctor_id) UNIQUE — one case per pair.
        `group_db_id` is written on INSERT; an existing row keeps its value (the
        migration backfill covers pre-existing rows; ф5а §4.9). REQUIRED, no
        default (post-work type review): a caller must STATE the routing group —
        an explicit None is the legacy shape, a forgotten one is a type error."""
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "INSERT INTO call_bot.doctor_cases "
                "(contact_id, doctor_id, group_db_id) "
                "VALUES ($1, $2, $3) ON CONFLICT (contact_id, doctor_id) DO NOTHING",
                contact_id,
                doctor_id,
                group_db_id,
            )
            row = await conn.fetchrow(
                "SELECT * FROM call_bot.doctor_cases "
                "WHERE contact_id=$1 AND doctor_id=$2",
                contact_id,
                doctor_id,
            )
        return _case_from_row(row)

    async def get(self, case_id: int) -> DoctorCase | None:
        """The case row by id, or None."""
        row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.doctor_cases WHERE id=$1", case_id
        )
        return _case_from_row(row) if row is not None else None

    async def by_contact_and_doctor(
        self, contact_id: int, doctor_id: int
    ) -> DoctorCase | None:
        """The girl's case with THIS doctor (f7 §4.11 — the manager-question
        route resolves duty → primary doctor → case; None = never reached)."""
        row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.doctor_cases"
            " WHERE contact_id = $1 AND doctor_id = $2"
            " ORDER BY id DESC LIMIT 1",
            contact_id,
            doctor_id,
        )
        return None if row is None else _case_from_row(row)

    async def by_thread(
        self, thread_id: int, doctor_ids: frozenset[int]
    ) -> DoctorCase | None:
        """The live case behind a topic — scoped to the GROUP's doctors (ф5).

        A topic thread id is unique per group only, and there are two doctor
        groups: without the scope, a thread id could resolve to the other
        group's girl.
        """
        row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.doctor_cases "
            "WHERE topic_thread_id = $1 AND doctor_id = ANY($2::bigint[])",
            thread_id,
            list(doctor_ids),
        )
        return _case_from_row(row) if row is not None else None

    async def read_snapshot(self, case_id: int) -> DoctorCaseSnapshot:
        """Validate the typed snapshot off the jsonb column (DB = source of truth)."""
        row = await self._pool.fetchrow(
            "SELECT snapshot FROM call_bot.doctor_cases WHERE id=$1", case_id
        )
        if row is None:
            msg = f"doctor_case {case_id} not found"
            raise ValueError(msg)
        return DoctorCaseSnapshot.model_validate(row["snapshot"])

    async def apply_to_snapshot(
        self,
        case_id: int,
        mutate: Callable[[DoctorCaseSnapshot], DoctorCaseSnapshot],
    ) -> DoctorCaseSnapshot:
        """Atomic read-modify-write in ONE txn under the row's `FOR UPDATE` lock.

        Reading under the same lock that gates the write serializes concurrent
        rounds on the same case — a stale read cannot clobber a fill another
        round just made. `mutate` MUST be pure (it runs inside the open txn).
        """
        async with self._pool.acquire() as conn, conn.transaction():
            row = await conn.fetchrow(
                "SELECT snapshot FROM call_bot.doctor_cases WHERE id=$1 FOR UPDATE",
                case_id,
            )
            if row is None:
                msg = f"doctor_case {case_id} not found"
                raise ValueError(msg)
            new_snapshot = mutate(DoctorCaseSnapshot.model_validate(row["snapshot"]))
            await conn.execute(
                "UPDATE call_bot.doctor_cases "
                "SET snapshot=$2, last_activity_at=now() WHERE id=$1",
                case_id,
                new_snapshot.model_dump(mode="json"),
            )
        return new_snapshot

    async def set_topic_thread(
        self, case_id: int, thread_id: int, *, created_by: int
    ) -> None:
        """Bind the personal topic thread + append a TOPIC_CREATED event."""
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE call_bot.doctor_cases "
                "SET topic_thread_id=$2, last_activity_at=now() WHERE id=$1",
                case_id,
                thread_id,
            )
            await self._insert_event(
                conn,
                case_id=case_id,
                event_type=DoctorCaseEventType.TOPIC_CREATED,
                payload={"thread_id": thread_id},
                created_by=created_by,
            )

    async def mark_topic_swept(self, case_id: int) -> None:
        """NULL the thread + append TOPIC_SWEPT (the sweep write-port target)."""
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE call_bot.doctor_cases SET topic_thread_id=NULL WHERE id=$1",
                case_id,
            )
            await self._insert_event(
                conn,
                case_id=case_id,
                event_type=DoctorCaseEventType.TOPIC_SWEPT,
                payload={},
                created_by=0,
            )

    async def touch_activity(self, case_id: int) -> None:
        """Bump last_activity_at (defers the idle sweep)."""
        await self._pool.execute(
            "UPDATE call_bot.doctor_cases SET last_activity_at=now() WHERE id=$1",
            case_id,
        )

    async def set_pending_question(self, case_id: int, *, value: bool) -> None:
        """f9 §4.3 item 16: hold or release the sweep on an open doctor question.

        The write TOUCHES `last_activity_at` in the same statement, so clearing
        the hold restarts the 12h idle clock FROM the answer — a case that sat
        two days waiting for the doctor is not instantly sweepable the moment he
        rules."""
        await self._pool.execute(
            "UPDATE call_bot.doctor_cases "
            "SET pending_question=$2, last_activity_at=now() WHERE id=$1",
            case_id,
            value,
        )

    async def overdue_topics(self, cutoff: datetime) -> list[DoctorOverdueRow]:
        """Cases with a live topic, no pending question, idle since before cutoff."""
        rows = await self._pool.fetch(
            """
            SELECT id, doctor_id, topic_thread_id
            FROM call_bot.doctor_cases
            WHERE topic_thread_id IS NOT NULL
              AND NOT pending_question
              AND last_activity_at < $1
            ORDER BY id
            """,
            cutoff,
        )
        return [
            DoctorOverdueRow(
                case_id=r["id"],
                doctor_id=r["doctor_id"],
                topic_thread_id=r["topic_thread_id"],
            )
            for r in rows
        ]

    async def has_verdict_committed(self, case_id: int, round_no: int) -> bool:
        """True once a VERDICT_COMMITTED event exists for this round (ф5 G6) —
        the tap handlers' re-check: a stale keyboard must never re-open choosing
        on a case the doctor already decided."""
        return bool(
            await self._pool.fetchval(
                """
                SELECT EXISTS (
                    SELECT 1 FROM call_bot.doctor_case_events
                    WHERE case_id = $1 AND event_type = $2
                      AND payload->>'round_no' = $3
                )
                """,
                case_id,
                DoctorCaseEventType.VERDICT_COMMITTED.value,
                str(round_no),
            )
        )

    async def latest_verdict_committed(self, case_id: int) -> CommittedVerdict | None:
        """The latest VERDICT_COMMITTED event — the rebuild's truth (ф5 §4.8).
        A superseded verdict is simply an older row; latest wins, as in the fold."""
        row = await self._pool.fetchrow(
            """
            SELECT payload FROM call_bot.doctor_case_events
            WHERE case_id = $1 AND event_type = $2
            ORDER BY id DESC LIMIT 1
            """,
            case_id,
            DoctorCaseEventType.VERDICT_COMMITTED.value,
        )
        if row is None:
            return None
        return _committed_from_payload(row["payload"])

    async def verdicts_committed(self, case_id: int) -> list[CommittedVerdict]:
        """Every round's latest committed verdict, ordered by round (ф6 T10
        rebuild). A superseded verdict is an older row → latest-per-round wins."""
        rows = await self._pool.fetch(
            # ORDER BY id is LOAD-BEARING: the by_round dict below keeps the
            # LAST row per round, so ascending insert order = latest wins.
            """
            SELECT payload FROM call_bot.doctor_case_events
            WHERE case_id = $1 AND event_type = $2
            ORDER BY id
            """,
            case_id,
            DoctorCaseEventType.VERDICT_COMMITTED.value,
        )
        by_round: dict[int, CommittedVerdict] = {}
        for row in rows:
            cv = _committed_from_payload(row["payload"])
            by_round[cv.round_no] = cv
        return [by_round[n] for n in sorted(by_round)]

    async def insert_event(
        self,
        case_id: int,
        event_type: DoctorCaseEventType,
        payload: dict[str, Any],
        created_by: int,
    ) -> None:
        """Append one row to the case event log."""
        async with self._pool.acquire() as conn:
            await self._insert_event(
                conn,
                case_id=case_id,
                event_type=event_type,
                payload=payload,
                created_by=created_by,
            )

    @staticmethod
    async def _insert_event(
        conn: asyncpg.Connection,
        *,
        case_id: int,
        event_type: DoctorCaseEventType,
        payload: dict[str, Any],
        created_by: int,
    ) -> None:
        await conn.execute(
            "INSERT INTO call_bot.doctor_case_events "
            "(case_id, event_type, payload, created_by) VALUES ($1, $2, $3, $4)",
            case_id,
            event_type.value,
            payload,
            created_by,
        )
