"""Append-only event store access."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import asyncpg
import structlog

from selection.models.candidate_event import CandidateEvent
from selection.models.enums import EventType, FilterCategory

logger = structlog.get_logger(__name__)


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
        # `asyncpg.ForeignKeyViolationError` propagates when contact_id is stale — that's a
        # programmer bug in the caller, should crash loudly (error-handling skill, "Fail fast").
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
        logger.info(
            "event_appended",
            event_type=event_type.value,
            event_id=row["id"],
            contact_id=contact_id,
            created_by=created_by,
        )
        return row["id"]

    async def append_many(
        self, events: Sequence[dict[str, Any]],
    ) -> list[int]:
        """Atomic batch insert.

        Loop per row is fine at the S1b use-case scale (≤2 rows — complete_and_schedule).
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
        self, contact_id: int,
    ) -> list[CandidateEvent]:
        rows = await self._pool.fetch(
            """
            SELECT id, contact_id, event_type, payload, created_at, created_by
            FROM call_bot.candidate_events
            WHERE contact_id = $1
            ORDER BY created_at, id
            """,
            contact_id,
        )
        return [CandidateEvent.model_validate(dict(r)) for r in rows]

    async def get_batch_for_contacts(
        self, contact_ids: Sequence[int],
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
            result[r["contact_id"]].append(
                CandidateEvent.model_validate(dict(r)),
            )
        return result

    async def get_counts_by_category(
        self, telegram_id: int,
    ) -> dict[FilterCategory, int]:
        """S7 wires real predicates. S1b returns all zeros so callers behave consistently."""
        return dict.fromkeys(FilterCategory, 0)
