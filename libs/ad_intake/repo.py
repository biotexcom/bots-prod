"""AdIntakeRepository — asyncpg access to call_bot.* for ad intake.

No cross-project import: runs SQL on the shared `call_bot` schema directly,
the same established pattern as the `potential` project. Phones store digits
WITHOUT `+` (matching existing contacts) via `normalize_phone`.
"""

from __future__ import annotations

import asyncpg
import structlog

from libs.ad_intake.models import AdDedupMatch, ManagerSeat
from libs.common.constants import AD_ASSIGN_ADVISORY_LOCK_KEY

logger = structlog.get_logger(__name__)

# Allowed round-robin pool-flag columns. Whitelist (not interpolation of raw
# input) — security.md §5 / postgres-patterns §1. W2 adds
# "receives_whatsapp_ad_leads" + "receives_telegram_ad_leads" once its migration
# creates them (number assigned at W2 execution); W1 ships no migration so only
# the existing column is listed.
_POOL_FLAG_COLUMNS: frozenset[str] = frozenset({"receives_ad_leads"})


class AdIntakeRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    def acquire(self) -> asyncpg.pool.PoolAcquireContext:
        """Expose pool acquisition so the service owns the submit transaction."""
        return self._pool.acquire()

    async def lock_ad_assignment_on_conn(self, conn: asyncpg.Connection) -> None:
        """Serialize the count→assign critical section across concurrent submits.

        Transaction-scoped advisory lock: held until commit, so a second submit
        blocks until the first commits and then re-reads a fresh assigned-count.
        Ad intake is low-volume (webhook leads) — global serialization is cheap.
        """
        await conn.execute(
            "SELECT pg_advisory_xact_lock($1)", AD_ASSIGN_ADVISORY_LOCK_KEY
        )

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

    async def find_trashed_contact_by_phone_on_conn(
        self, conn: asyncpg.Connection, phone: str
    ) -> int | None:
        # contact_phones_trash.phone is indexed (migration 011). The trash PK is
        # the surrogate trash_id (migration 012); contacts_trash.id preserves the
        # original (non-unique) contact number. Newest trashing wins (E7 parity
        # with the live lookup).
        trashed_id: int | None = await conn.fetchval(
            """SELECT ct.id
               FROM call_bot.contact_phones_trash cpt
               JOIN call_bot.contacts_trash ct ON ct.trash_id = cpt.contact_trash_id
               WHERE cpt.phone = $1
               ORDER BY ct.trashed_at DESC NULLS LAST, ct.trash_id DESC
               LIMIT 1""",
            phone,
        )
        return trashed_id

    async def get_ad_receiver_seats_on_conn(
        self, conn: asyncpg.Connection, *, pool_flag_column: str, recency_source: str
    ) -> list[ManagerSeat]:
        if pool_flag_column not in _POOL_FLAG_COLUMNS:
            raise ValueError(f"pool_flag_column not whitelisted: {pool_flag_column!r}")
        return await self._seats(
            conn, pool_flag_column=pool_flag_column, recency_source=recency_source
        )

    async def get_active_seats_on_conn(
        self, conn: asyncpg.Connection, *, recency_source: str
    ) -> list[ManagerSeat]:
        return await self._seats(
            conn, pool_flag_column=None, recency_source=recency_source
        )

    async def _seats(
        self,
        conn: asyncpg.Connection,
        *,
        pool_flag_column: str | None,
        recency_source: str,
    ) -> list[ManagerSeat]:
        # pool_flag_column is whitelist-validated by the caller before reaching
        # the f-string; recency_source is a bound $1 parameter. No raw
        # interpolation. When pool_flag_column is None, no pool filter is added,
        # so every active manager qualifies (the fallback pool).
        pool_filter = f"AND m.{pool_flag_column}" if pool_flag_column else ""
        rows = await conn.fetch(
            f"""SELECT m.telegram_id, m.pseudonym, last.last_at AS last_assigned_at,
                       coalesce(load.n, 0) AS assigned_count
                FROM call_bot.managers m
                LEFT JOIN (
                    SELECT assigned_to, max(assigned_at) AS last_at
                    FROM call_bot.contacts
                    WHERE source = $1 AND assigned_to IS NOT NULL
                    GROUP BY assigned_to
                ) last ON last.assigned_to = m.telegram_id
                LEFT JOIN (
                    SELECT assigned_to, count(*) AS n
                    FROM call_bot.contacts
                    WHERE status = 'assigned' AND assigned_to IS NOT NULL
                    GROUP BY assigned_to
                ) load ON load.assigned_to = m.telegram_id
                WHERE m.is_active {pool_filter}""",
            recency_source,
        )
        return [
            ManagerSeat(
                telegram_id=r["telegram_id"],
                pseudonym=r["pseudonym"],
                last_assigned_at=r["last_assigned_at"],
                assigned_count=r["assigned_count"],
            )
            for r in rows
        ]

    async def create_ad_contact_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        name: str | None,
        age: int | None,
        source: str,
        assigned_to: int | None,
        has_uz_phone: bool,
    ) -> int:
        contact_id: int = await conn.fetchval(
            """INSERT INTO call_bot.contacts
                   (name, age, status, assigned_to, assigned_at, source,
                    has_uz_phone)
               VALUES ($1, $2,
                       CASE WHEN $3::bigint IS NULL THEN 'new' ELSE 'assigned' END,
                       $3::bigint,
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
               SET status = CASE WHEN $3::bigint IS NULL THEN 'new' ELSE 'assigned' END,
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
