"""The ✅-in-flight trace (fix-2 §4.11).

One row per confirm whose card was already redrawn but whose background work has
not landed. Written synchronously BEFORE the redraw, deleted when the work
lands; a startup lifespan step pages whatever is left and repaints the card
back, so the card can never lie past one restart.

Local-Postgres repo: no `@stamina.retry` — the asyncpg Pool owns reconnection
(`error-handling.md` §4).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import asyncpg


@dataclass(frozen=True, slots=True)
class UnfinishedConfirmRow:
    """One confirm still in flight."""

    id: int
    contact_id: int
    manager_id: int
    facts: dict[str, Any] | None
    confirm_msg_id: int
    created_at: datetime


def _row(record: asyncpg.Record) -> UnfinishedConfirmRow:
    raw = record["facts"]
    facts = json.loads(raw) if isinstance(raw, str) else raw
    return UnfinishedConfirmRow(
        id=record["id"],
        contact_id=record["contact_id"],
        manager_id=record["manager_id"],
        facts=facts,
        confirm_msg_id=record["confirm_msg_id"],
        created_at=record["created_at"],
    )


class UnfinishedConfirmsRepo:
    """Open · close · sweep the ✅-in-flight traces."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def insert(
        self,
        *,
        contact_id: int,
        manager_id: int,
        facts: dict[str, Any] | None,
        confirm_msg_id: int,
    ) -> int:
        """Open the trace; returns the row id the caller deletes on success."""
        return int(
            await self._pool.fetchval(
                """
                INSERT INTO call_bot.unfinished_confirms
                    (contact_id, manager_id, facts, confirm_msg_id)
                VALUES ($1, $2, $3, $4)
                RETURNING id
                """,
                contact_id,
                manager_id,
                facts,
                confirm_msg_id,
            )
        )

    async def delete(self, row_id: int) -> None:
        """Close the trace — the background work landed."""
        await self._pool.execute(
            "DELETE FROM call_bot.unfinished_confirms WHERE id = $1", row_id
        )

    async def stale(self, older_than_s: int) -> list[UnfinishedConfirmRow]:
        """Traces older than `older_than_s` — the startup sweep's input."""
        rows = await self._pool.fetch(
            """
            SELECT id, contact_id, manager_id, facts, confirm_msg_id, created_at
            FROM call_bot.unfinished_confirms
            WHERE created_at < now() - make_interval(secs => $1)
            ORDER BY created_at
            """,
            older_than_s,
        )
        return [_row(r) for r in rows]
