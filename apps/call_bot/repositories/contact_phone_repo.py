"""ContactPhone repository — data access for call_bot.contact_phones via asyncpg."""

from __future__ import annotations

from itertools import batched

import asyncpg
import structlog

from apps.call_bot.models.archive_history import ArchiveHistory
from apps.call_bot.models.contact_phone import ContactPhone
from apps.call_bot.repositories.protocols import PhoneRow

logger = structlog.get_logger(__name__)


class ContactPhoneRepository:
    """asyncpg wrapper for contact_phones table."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def get_by_contact_id(self, contact_id: int) -> list[ContactPhone]:
        rows = await self._pool.fetch(
            """SELECT * FROM call_bot.contact_phones
               WHERE contact_id = $1
               ORDER BY is_primary DESC, id""",
            contact_id,
        )
        logger.debug("phones_fetched", contact_id=contact_id, count=len(rows))
        return [ContactPhone.model_validate(dict(r)) for r in rows]

    async def get_archive_history_by_contact(
        self, contact_id: int
    ) -> ArchiveHistory | None:
        """Newest archive record matching this contact's phone(s) + total count.

        Self-contained by contact_id so it runs concurrently in the card
        TaskGroup. The `matched` CTE de-duplicates by `DISTINCT ct.trash_id` —
        each archival is its own record (surrogate key), so this is the true
        count of separate archivals; a contact sharing several phones with one
        past archive still collapses to that one trash_id. Postgres forbids
        `count(DISTINCT …) OVER ()`, hence the CTE. Over the deduped set:
        count(*) OVER() is the archive total, LIMIT 1 the newest record. A
        LEFT JOIN LATERAL pulls the latest `contact_archived` event for that
        record, keyed by the preserved contact number (`ct.id`, which is what
        `candidate_events.contact_id` stores), so Потенциальные free text
        surfaces; obzvon-archived rows have no event (reason_code stays NULL →
        render uses the trash_reason fallback).
        """
        row = await self._pool.fetchrow(
            """WITH matched AS (
                   SELECT DISTINCT ct.trash_id,
                          ct.id AS contact_number,
                          ct.trash_reason,
                          ct.trashed_at
                   FROM call_bot.contact_phones cp
                   JOIN call_bot.contact_phones_trash cpt ON cpt.phone = cp.phone
                   JOIN call_bot.contacts_trash ct ON ct.trash_id = cpt.contact_trash_id
                   WHERE cp.contact_id = $1
               )
               SELECT m.trash_reason,
                      m.trashed_at,
                      ce.reason_code,
                      ce.full_ru,
                      ce.full_uz,
                      count(*) OVER () AS total
               FROM matched m
               LEFT JOIN LATERAL (
                   SELECT e.payload->>'reason_code' AS reason_code,
                          e.payload->>'full_ru'     AS full_ru,
                          e.payload->>'full_uz'     AS full_uz
                   FROM call_bot.candidate_events e
                   WHERE e.contact_id = m.contact_number
                     AND e.event_type = 'contact_archived'
                   ORDER BY e.created_at DESC
                   LIMIT 1
               ) ce ON true
               ORDER BY m.trashed_at DESC, m.trash_id DESC
               LIMIT 1""",
            contact_id,
        )
        if row is None:
            return None
        return ArchiveHistory(
            reason=row["trash_reason"] or "",
            archived_at=row["trashed_at"],
            count=int(row["total"]),
            reason_code=row["reason_code"],
            full_ru=row["full_ru"] or "",
            full_uz=row["full_uz"] or "",
        )

    async def replace_phones(
        self,
        contact_id: int,
        phones: list[PhoneRow],
    ) -> list[ContactPhone]:
        rows = await self._pool.fetch(
            "SELECT * FROM call_bot.replace_contact_phones($1, $2::jsonb)",
            contact_id,
            phones,
        )
        logger.info("phones_replaced", contact_id=contact_id, count=len(rows))
        return [ContactPhone.model_validate(dict(r)) for r in rows]

    async def replace_phones_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        phones: list[PhoneRow],
    ) -> None:
        """`replace_contact_phones` RPC on a caller-supplied connection.

        Folds phones into the contact-create transaction so a manually-added
        woman appears in «Потенциальные» complete (contact + phones + pipeline)
        or not at all.
        """
        await conn.execute(
            "SELECT call_bot.replace_contact_phones($1, $2::jsonb)",
            contact_id,
            phones,
        )
        logger.info("phones_replaced_on_conn", contact_id=contact_id, count=len(phones))

    async def find_owner_by_phone(
        self,
        phone: str,
    ) -> tuple[int, str] | None:
        normalized = phone.lstrip("+")
        row = await self._pool.fetchrow(
            "SELECT c.assigned_to, m.pseudonym"
            " FROM call_bot.contact_phones cp"
            " JOIN call_bot.contacts c ON c.id = cp.contact_id"
            " JOIN call_bot.managers m"
            "   ON m.telegram_id = c.assigned_to"
            " WHERE cp.phone = $1 OR cp.phone = $2"
            " LIMIT 1",
            normalized,
            "+" + normalized,
        )
        if row is None:
            return None
        return int(row["assigned_to"]), row["pseudonym"]

    async def get_existing_phones(self, phones: list[str]) -> set[str]:
        if not phones:
            return set()
        result: set[str] = set()
        for chunk in batched(phones, 500, strict=False):
            rows = await self._pool.fetch(
                "SELECT phone FROM call_bot.contact_phones"
                " WHERE phone = ANY($1::text[])",
                list(chunk),
            )
            result |= {row["phone"] for row in rows}
        logger.debug("phones_checked", requested=len(phones), existing=len(result))
        return result
