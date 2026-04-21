"""Thin read-only reader over call_bot.contacts for selection-specific queries."""

from __future__ import annotations

import asyncpg


class ContactSelectionRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def has_candidates_in_pipeline(self, telegram_id: int) -> bool:
        """True if the trainee has any active (hot/warm) pipeline contacts."""
        row = await self._pool.fetchrow(
            """
            SELECT 1
            FROM call_bot.contacts
            WHERE assigned_to = $1
              AND status IN ('hot', 'warm')
              AND pipeline_added_at IS NOT NULL
            LIMIT 1
            """,
            telegram_id,
        )
        return row is not None
