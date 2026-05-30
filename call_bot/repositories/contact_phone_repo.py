"""ContactPhone repository — data access for call_bot.contact_phones via asyncpg."""

from __future__ import annotations

from itertools import batched

import asyncpg
import structlog

from call_bot.models.archive_history import ArchiveHistory
from call_bot.models.contact_phone import ContactPhone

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
        TaskGroup (no dependency on the separately-fetched phones). One indexed
        query: COUNT(*) OVER() gives the true total; LIMIT 1 the newest row.
        """
        row = await self._pool.fetchrow(
            """SELECT ct.trash_reason,
                      ct.trashed_at,
                      count(*) OVER () AS total
               FROM call_bot.contact_phones cp
               JOIN call_bot.contact_phones_trash cpt ON cpt.phone = cp.phone
               JOIN call_bot.contacts_trash ct ON ct.id = cpt.contact_trash_id
               WHERE cp.contact_id = $1
               ORDER BY ct.trashed_at DESC
               LIMIT 1""",
            contact_id,
        )
        if row is None:
            return None
        return ArchiveHistory(
            reason=row["trash_reason"] or "",
            archived_at=row["trashed_at"],
            count=int(row["total"]),
        )

    async def replace_phones(
        self,
        contact_id: int,
        phones: list[dict[str, object]],
    ) -> list[ContactPhone]:
        rows = await self._pool.fetch(
            "SELECT * FROM call_bot.replace_contact_phones($1, $2::jsonb)",
            contact_id,
            phones,
        )
        logger.info("phones_replaced", contact_id=contact_id, count=len(rows))
        return [ContactPhone.model_validate(dict(r)) for r in rows]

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
