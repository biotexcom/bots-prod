"""Thin read-only reader over call_bot.contacts for potential-specific queries."""

from __future__ import annotations

import asyncpg
import structlog

from apps.potential.models.enums import FilterCategory
from apps.potential.models.list_page import ContactRow

logger = structlog.get_logger(__name__)


class ContactPotentialRepository:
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

    async def get_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        offset: int,
        limit: int,
    ) -> list[ContactRow]:
        """One SQL, partial index `idx_contacts_pipeline_active` picks rows.

        S2: `filter_` is accepted but ignored -- only the "no filter" list path
        is wired. S7 adds category predicates. ORDER BY (pipeline_added_at, id)
        is LOAD-BEARING -- compute_finality / compute_track_* expect stable
        per-contact event chronology upstream (see Risk R15).
        """
        rows = await self._pool.fetch(
            """
            SELECT id, name, pipeline_added_at, program_type
            FROM call_bot.contacts
            WHERE assigned_to = $1
              AND status IN ('hot', 'warm')
              AND pipeline_added_at IS NOT NULL
            ORDER BY pipeline_added_at DESC, id DESC
            OFFSET $2 LIMIT $3
            """,
            telegram_id,
            offset,
            limit,
        )
        return [
            ContactRow(
                id=r["id"],
                name=r["name"],
                pipeline_added_at=r["pipeline_added_at"],
                program_type=r["program_type"],
            )
            for r in rows
        ]

    async def get_filter_counts(
        self,
        telegram_id: int,
    ) -> dict[FilterCategory, int]:
        """S2 stub: zero per category. S7 implements with COUNT(*) FILTER."""
        return dict.fromkeys(FilterCategory, 0)

    async def count_active(self, telegram_id: int) -> int:
        """Total active pipeline contacts for trainee (no filter)."""
        row = await self._pool.fetchrow(
            """
            SELECT COUNT(*) AS n
            FROM call_bot.contacts
            WHERE assigned_to = $1
              AND status IN ('hot', 'warm')
              AND pipeline_added_at IS NOT NULL
            """,
            telegram_id,
        )
        assert row is not None
        return int(row["n"])

    async def get_active_ids(self, telegram_id: int) -> dict[int, str | None]:
        rows = await self._pool.fetch(
            """
            SELECT id, program_type FROM call_bot.contacts
            WHERE assigned_to = $1
              AND status IN ('hot', 'warm')
              AND pipeline_added_at IS NOT NULL
            """,
            telegram_id,
        )
        return {r["id"]: r["program_type"] for r in rows}

    async def set_program_type(
        self,
        contact_id: int,
        program_type: str,
    ) -> bool:
        """Upsert — overwrites whenever the value differs (B7: latest choice
        wins), via the call_bot.set_program_type RPC.

        Returns True if the row changed, False if program_type already matched
        or the contact does not exist (the RPC returns FOUND for both).
        """
        result: bool = await self._pool.fetchval(
            "SELECT call_bot.set_program_type($1, $2)",
            contact_id,
            program_type,
        )
        return bool(result)

    async def get_program_type(self, contact_id: int) -> str | None:
        """Current persisted program_type (NULL until the first choice)."""
        value: str | None = await self._pool.fetchval(
            "SELECT program_type FROM call_bot.contacts WHERE id = $1",
            contact_id,
        )
        return value
