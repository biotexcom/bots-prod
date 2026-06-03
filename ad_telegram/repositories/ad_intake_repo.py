"""AdIntakeRepository — asyncpg access to call_bot.* for ad intake.

No cross-project import: runs SQL on the shared `call_bot` schema directly,
the same established pattern as the `potential` project. Phones store digits
WITHOUT `+` (matching existing contacts) via `normalize_phone`.
"""

from __future__ import annotations

import asyncpg
import structlog

from ad_telegram.models.intake import AdDedupMatch, ManagerSeat
from libs.common.ad_sources import AD_SOURCES

logger = structlog.get_logger(__name__)

_AD_SOURCE_LIST = list(AD_SOURCES)


class AdIntakeRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    def acquire(self) -> asyncpg.pool.PoolAcquireContext:
        """Expose pool acquisition so the service owns the submit transaction."""
        return self._pool.acquire()

    async def find_live_contact_by_phone_on_conn(
        self, conn: asyncpg.Connection, phone: str
    ) -> AdDedupMatch | None:
        # LEFT JOIN managers (NOT inner — must find assigned_to=NULL `new` rows).
        row = await conn.fetchrow(
            """SELECT c.id, c.status, m.pseudonym
               FROM call_bot.contact_phones cp
               JOIN call_bot.contacts c ON c.id = cp.contact_id
               LEFT JOIN call_bot.managers m ON m.telegram_id = c.assigned_to
               WHERE cp.phone = $1
               ORDER BY c.id DESC
               LIMIT 1""",
            phone,
        )
        if row is None:
            return None
        return AdDedupMatch(
            contact_id=row["id"],
            status=row["status"],
            assigned_pseudonym=row["pseudonym"],
        )

    async def get_ad_receiver_seats_on_conn(
        self, conn: asyncpg.Connection
    ) -> list[ManagerSeat]:
        return await self._seats(conn, ad_receivers_only=True)

    async def get_active_seats_on_conn(
        self, conn: asyncpg.Connection
    ) -> list[ManagerSeat]:
        return await self._seats(conn, ad_receivers_only=False)

    async def _seats(
        self, conn: asyncpg.Connection, *, ad_receivers_only: bool
    ) -> list[ManagerSeat]:
        # No string interpolation: the receivers-only filter is a bound boolean.
        # When ad_receivers_only is False, ``NOT $2`` is true and the OR short-
        # circuits, so every active manager qualifies (receives_ad_leads is
        # NOT NULL DEFAULT false — no NULL edge case).
        rows = await conn.fetch(
            """SELECT m.telegram_id, m.pseudonym, last.last_at AS last_assigned_at
                FROM call_bot.managers m
                LEFT JOIN (
                    SELECT assigned_to, max(assigned_at) AS last_at
                    FROM call_bot.contacts
                    WHERE source = ANY($1::text[]) AND assigned_to IS NOT NULL
                    GROUP BY assigned_to
                ) last ON last.assigned_to = m.telegram_id
                WHERE m.is_active AND (NOT $2::boolean OR m.receives_ad_leads)""",
            _AD_SOURCE_LIST,
            ad_receivers_only,
        )
        return [
            ManagerSeat(
                telegram_id=r["telegram_id"],
                pseudonym=r["pseudonym"],
                last_assigned_at=r["last_assigned_at"],
            )
            for r in rows
        ]

    async def create_ad_contact_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        name: str,
        age: int,
        source: str,
        assigned_to: int | None,
        has_uz_phone: bool,
    ) -> int:
        contact_id: int = await conn.fetchval(
            """INSERT INTO call_bot.contacts
                   (name, age, status, assigned_to, assigned_at, source,
                    has_uz_phone)
               VALUES ($1, $2, 'assigned', $3::bigint,
                       CASE WHEN $3::bigint IS NULL THEN NULL ELSE now() END, $4, $5)
               RETURNING id""",
            name,
            age,
            assigned_to,
            source,
            has_uz_phone,
        )
        logger.info(
            "ad_lead_created",
            contact_id=contact_id,
            assigned_to=assigned_to,
            source=source,
        )
        return contact_id

    async def replace_primary_phone_on_conn(
        self, conn: asyncpg.Connection, contact_id: int, *, phone: str
    ) -> None:
        await conn.execute(
            "SELECT call_bot.replace_contact_phones($1, $2::jsonb)",
            contact_id,
            [{"phone": phone, "country_code": "UZ", "is_primary": True}],
        )

    async def refresh_ad_contact_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        source: str,
        assigned_to: int | None,
    ) -> None:
        await conn.execute(
            """UPDATE call_bot.contacts
               SET status = 'assigned',
                   source = $2,
                   assigned_to = $3::bigint,
                   assigned_at = CASE WHEN $3::bigint IS NULL THEN NULL ELSE now() END,
                   ad_first_called_at = NULL,
                   disposition = NULL,
                   disposition_at = NULL,
                   disposition_by = NULL,
                   last_call_status = NULL,
                   noanswer_streak = 0
               WHERE id = $1""",
            contact_id,
            source,
            assigned_to,
        )
        logger.info("ad_lead_refreshed", contact_id=contact_id, assigned_to=assigned_to)

    async def set_source_on_conn(
        self, conn: asyncpg.Connection, contact_id: int, *, source: str
    ) -> None:
        await conn.execute(
            "UPDATE call_bot.contacts SET source = $2 WHERE id = $1",
            contact_id,
            source,
        )
