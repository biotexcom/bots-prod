"""ContactPhone repository — data access for call_bot.contact_phones via asyncpg."""

from __future__ import annotations

from itertools import batched

import asyncpg
import structlog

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

    async def bulk_insert_phones(self, rows: list[dict[str, object]]) -> int:
        if not rows:
            return 0
        total = 0
        for chunk in batched(rows, 500, strict=False):
            result = await self._pool.fetch(
                """INSERT INTO call_bot.contact_phones
                   (contact_id, phone, country_code, is_primary)
                   SELECT * FROM unnest(
                       $1::bigint[], $2::text[], $3::text[], $4::boolean[]
                   )
                   RETURNING id""",
                [r["contact_id"] for r in chunk],
                [r["phone"] for r in chunk],
                [r.get("country_code", "UZ") for r in chunk],
                [r.get("is_primary", False) for r in chunk],
            )
            total += len(result)
        logger.debug("phones_bulk_inserted", count=total)
        return total
