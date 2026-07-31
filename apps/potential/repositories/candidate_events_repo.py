"""Append-only event store access."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

import asyncpg
import structlog

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, FilterCategory

logger = structlog.get_logger(__name__)

_GET_FOR_CONTACT_SQL = """
    SELECT id, contact_id, event_type, payload, created_at, created_by
    FROM call_bot.candidate_events
    WHERE contact_id = $1
    ORDER BY created_at, id
"""


def _normalize_payload(raw: Any) -> dict[str, Any]:
    """A jsonb payload must be an object. Six legacy `contact_reassigned` rows
    were double-encoded (a JSON *string* holding the JSON object), so asyncpg
    decodes them to `str` — recover the dict, and guard any other shape to `{}`
    so one malformed row never crashes a read (the report folds `.get()` over
    every payload). Recovering the dict keeps the real data (e.g. the reassign
    target name) visible."""
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except (ValueError, TypeError):
            parsed = None
        if isinstance(parsed, dict):
            return parsed
    # Unrecoverable shape (not a dict, not an object-encoding string). Recover to
    # {} so one malformed row never crashes a read, but log at ERROR — mirrors
    # _row_to_event's drift log so TelegramErrorHandler forwards it to the topic
    # (no silent payload corruption; logging.md §5, prod incident 2026-06-15).
    logger.error("candidate_event_payload_unrecoverable", raw_type=type(raw).__name__)
    return {}


def _row_to_event(row: asyncpg.Record) -> CandidateEvent | None:
    """Build a CandidateEvent, skipping any row whose event_type is outside the
    EventType enum.

    A drifted / unknown event_type must NOT wedge the read: failing loudly here
    aborts a contact's whole history read AND the obzvon-lock roster fold over
    every other contact (prod incident 2026-06-08 — 'contact_reassigned' was
    written but missing from the enum, crashing the gate). Skip the row and log
    at ERROR so `TelegramErrorHandler` still forwards the drift to the error
    topic — resilient read, no silent loss of visibility.
    """
    raw_type = row["event_type"]
    try:
        event_type = EventType(raw_type)
    except ValueError:
        logger.exception(
            "candidate_event_unknown_type",
            event_type=raw_type,
            contact_id=row["contact_id"],
            event_id=row["id"],
        )
        return None
    return CandidateEvent(
        id=row["id"],
        contact_id=row["contact_id"],
        event_type=event_type,
        payload=_normalize_payload(row["payload"]),
        created_at=row["created_at"],
        created_by=row["created_by"],
    )


class CandidateEventsRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def append(
        self,
        *,
        contact_id: int,
        event_type: EventType,
        payload: dict[str, Any],
        created_by: int | None,
    ) -> int:
        # `asyncpg.ForeignKeyViolationError` propagates when contact_id is
        # stale — programmer bug in caller; crash loudly ("Fail fast").
        row = await self._pool.fetchrow(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            contact_id,
            event_type.value,
            payload,
            created_by,
        )
        assert row is not None
        event_id: int = row["id"]
        logger.info(
            "event_appended",
            event_type=event_type.value,
            event_id=event_id,
            contact_id=contact_id,
            created_by=created_by,
        )
        return event_id

    async def append_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        contact_id: int,
        event_type: EventType,
        payload: dict[str, Any],
        created_by: int | None,
    ) -> int:
        """Append an event using a caller-supplied connection.

        Phase S6 enabler: services running multi-statement transactions
        (FinaleService / ArchiveService / ReturnToQueueService) open
        their own `pool.acquire() + conn.transaction()` and pass `conn`
        down so the event row is committed atomically with the
        `contacts` UPDATE / `move_to_trash` RPC.
        """
        row = await conn.fetchrow(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            contact_id,
            event_type.value,
            payload,
            created_by,
        )
        assert row is not None
        event_id: int = row["id"]
        logger.info(
            "event_appended_on_conn",
            event_type=event_type.value,
            event_id=event_id,
            contact_id=contact_id,
            created_by=created_by,
        )
        return event_id

    async def add_to_pipeline_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        contact_id: int,
        disposition: str,
        created_by: int,
    ) -> int:
        """Write `added_to_pipeline` inside the caller's transaction.

        Owns the potential-domain specifics so call_bot stays decoupled: the
        EventType value, the payload shape, and the optional link to a prior
        `contact_returned_to_queue` event. There may now be SEVERAL of those:
        the partial UNIQUE index that promised one per contact was dropped
        (potential/006, owner 2026-07-30) because a girl legitimately laps
        through the pipeline more than once, so the `ORDER BY ... LIMIT 1` is
        load-bearing disambiguation — it resolves the LATEST prior return, not
        "the" one. The lookup runs on the SAME
        `conn` (one indexed query, no extra pool acquire). `added_to_pipeline`
        itself has NO unique index: a contact may re-enter the pipeline across
        cycles, so repeated inserts are allowed by design (no dedup).
        """
        prev_id = await conn.fetchval(
            """
            SELECT id FROM call_bot.candidate_events
            WHERE contact_id = $1 AND event_type = $2
            ORDER BY created_at DESC, id DESC
            LIMIT 1
            """,
            contact_id,
            EventType.CONTACT_RETURNED_TO_QUEUE.value,
        )
        payload: dict[str, Any] = {"disposition": disposition}
        if prev_id is not None:
            payload["previous_queue_return_event_id"] = prev_id

        return await self.append_on_conn(
            conn,
            contact_id=contact_id,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload=payload,
            created_by=created_by,
        )

    async def append_many(
        self,
        events: Sequence[dict[str, Any]],
    ) -> list[int]:
        """Atomic batch insert.

        Loop per row is fine at S1b scale (≤2 rows — complete_and_schedule).
        If S4+ grows this past ~10 rows per call, switch to UNNEST with
        `copy_records_to_table` (postgres-patterns §8 batch inserts).
        """
        if not events:
            return []
        async with self._pool.acquire() as conn, conn.transaction():
            ids: list[int] = []
            for ev in events:
                row = await conn.fetchrow(
                    """
                    INSERT INTO call_bot.candidate_events
                        (contact_id, event_type, payload, created_by)
                    VALUES ($1, $2, $3, $4)
                    RETURNING id
                    """,
                    ev["contact_id"],
                    EventType(ev["event_type"]).value,
                    ev["payload"],
                    ev.get("created_by"),
                )
                assert row is not None
                ids.append(row["id"])
        return ids

    async def complete_and_schedule(
        self,
        *,
        contact_id: int,
        completed_event_type: EventType,
        completed_payload: dict[str, Any],
        scheduled_event_type: EventType,
        scheduled_payload: dict[str, Any],
        created_by: int | None,
    ) -> tuple[int, int]:
        async with self._pool.acquire() as conn, conn.transaction():
            completed_row = await conn.fetchrow(
                """
                INSERT INTO call_bot.candidate_events
                    (contact_id, event_type, payload, created_by)
                VALUES ($1, $2, $3, $4) RETURNING id
                """,
                contact_id,
                completed_event_type.value,
                completed_payload,
                created_by,
            )
            scheduled_row = await conn.fetchrow(
                """
                INSERT INTO call_bot.candidate_events
                    (contact_id, event_type, payload, created_by)
                VALUES ($1, $2, $3, $4) RETURNING id
                """,
                contact_id,
                scheduled_event_type.value,
                scheduled_payload,
                created_by,
            )
        assert completed_row is not None and scheduled_row is not None
        return completed_row["id"], scheduled_row["id"]

    async def get_for_contact(
        self,
        contact_id: int,
    ) -> list[CandidateEvent]:
        rows = await self._pool.fetch(_GET_FOR_CONTACT_SQL, contact_id)
        return [ev for r in rows if (ev := _row_to_event(r)) is not None]

    async def get_for_contact_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
    ) -> list[CandidateEvent]:
        """Same read on the CALLER's connection — for checks inside a transaction.

        A guard that already holds a transaction connection must not acquire a
        SECOND one from the pool: under load every request would hold one and
        wait for another (pool starvation), and the read would see a different
        snapshot than the locked row.
        """
        rows = await conn.fetch(_GET_FOR_CONTACT_SQL, contact_id)
        return [ev for r in rows if (ev := _row_to_event(r)) is not None]

    async def get_batch_for_contacts(
        self,
        contact_ids: Sequence[int],
    ) -> dict[int, list[CandidateEvent]]:
        if not contact_ids:
            return {}
        rows = await self._pool.fetch(
            """
            SELECT id, contact_id, event_type, payload, created_at, created_by
            FROM call_bot.candidate_events
            WHERE contact_id = ANY($1::bigint[])
            ORDER BY contact_id, created_at, id
            """,
            list(contact_ids),
        )
        result: dict[int, list[CandidateEvent]] = {cid: [] for cid in contact_ids}
        for r in rows:
            ev = _row_to_event(r)
            if ev is not None:
                result[ev.contact_id].append(ev)
        return result

    async def get_counts_by_category(
        self,
        telegram_id: int,
    ) -> dict[FilterCategory, int]:
        """S1b: all zeros (S7 wires real predicates so callers are consistent)."""
        return dict.fromkeys(FilterCategory, 0)
