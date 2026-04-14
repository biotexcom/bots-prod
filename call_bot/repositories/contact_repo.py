"""Contact repository — data access for call_bot.contacts via asyncpg."""

from __future__ import annotations

from itertools import batched
from typing import Any

import asyncpg
import structlog

from call_bot.errors import ContactNotFoundError
from call_bot.models.contact import Contact

logger = structlog.get_logger(__name__)


class ContactRepository:
    """asyncpg wrapper for call_bot.contacts table."""

    __slots__ = ("_pool",)

    _ALLOWED_COLUMNS: frozenset[str] = frozenset(
        {
            "name",
            "city",
            "age",
            "height",
            "weight",
            "children_count",
            "cesarean_count",
            "blood_type",
            "status",
            "disposition",
            "disposition_at",
            "disposition_by",
            "noanswer_streak",
            "assigned_to",
            "assigned_at",
            "last_call_status",
            "last_call_cause",
        }
    )

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def get_by_id(self, contact_id: int) -> Contact:
        row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.contacts WHERE id = $1",
            contact_id,
        )
        if row is None:
            raise ContactNotFoundError(contact_id=contact_id)
        logger.debug("contact_fetched", contact_id=contact_id)
        return Contact.model_validate(dict(row))

    async def assign_batch(
        self,
        telegram_id: int,
        count: int,
        after_id: int = 0,
    ) -> list[Contact]:
        rows = await self._pool.fetch(
            "SELECT * FROM call_bot.assign_batch($1, $2, $3)",
            telegram_id,
            count,
            after_id,
        )
        logger.info(
            "batch_assigned",
            telegram_id=telegram_id,
            count=len(rows),
            after_id=after_id,
        )
        return [Contact.model_validate(dict(r)) for r in rows]

    async def mark_called(
        self,
        contact_id: int,
        last_call_status: str,
        *,
        cause: int | None = None,
    ) -> None:
        await self._pool.execute(
            """UPDATE call_bot.contacts
               SET status = 'called', last_call_status = $1, last_call_cause = $2
               WHERE id = $3""",
            last_call_status,
            cause,
            contact_id,
        )
        logger.debug(
            "contact_marked_called",
            contact_id=contact_id,
            status=last_call_status,
            cause=cause,
        )

    async def mark_called_batch(
        self,
        updates: list[tuple[int, str, int | None]],
    ) -> None:
        if not updates:
            return
        ids, statuses, causes = zip(*updates, strict=True)
        await self._pool.execute(
            "SELECT call_bot.mark_called_batch("
            "$1::bigint[], $2::text[], $3::integer[])",
            list(ids),
            list(statuses),
            list(causes),
        )
        logger.debug("contacts_marked_called_batch", count=len(updates))

    async def get_assigned_ids(self, telegram_id: int) -> list[int]:
        rows = await self._pool.fetch(
            """SELECT id FROM call_bot.contacts
               WHERE assigned_to = $1 AND status = 'assigned'
               ORDER BY id""",
            telegram_id,
        )
        return [row["id"] for row in rows]

    async def get_assigned_contacts(self, telegram_id: int) -> list[Contact]:
        rows = await self._pool.fetch(
            """SELECT * FROM call_bot.contacts
               WHERE assigned_to = $1 AND status = 'assigned'
               ORDER BY id""",
            telegram_id,
        )
        logger.debug(
            "assigned_contacts_fetched",
            telegram_id=telegram_id,
            count=len(rows),
        )
        return [Contact.model_validate(dict(r)) for r in rows]

    async def release_assigned(self, telegram_id: int) -> int:
        rows = await self._pool.fetch(
            """UPDATE call_bot.contacts
               SET status = 'new', assigned_to = NULL, assigned_at = NULL
               WHERE assigned_to = $1 AND status = 'assigned'
               RETURNING id""",
            telegram_id,
        )
        count = len(rows)
        logger.info("contacts_released", telegram_id=telegram_id, count=count)
        return count

    async def count_all(self) -> int:
        count: int = await self._pool.fetchval(
            "SELECT count(*) FROM call_bot.contacts",
        )
        logger.debug("contacts_counted", count=count)
        return count

    async def get_id_at_offset(self, offset: int) -> int:
        row = await self._pool.fetchrow(
            "SELECT id FROM call_bot.contacts ORDER BY id LIMIT 1 OFFSET $1",
            offset,
        )
        if row is None:
            return 0
        logger.debug("contact_id_at_offset", offset=offset)
        return int(row["id"])

    async def bulk_insert(self, rows: list[dict[str, Any]]) -> list[int]:
        if not rows:
            return []
        ids: list[int] = []
        for chunk in batched(rows, 500, strict=False):
            ids.extend(await self._insert_chunk(list(chunk)))
        logger.debug("contacts_inserted", count=len(ids))
        return ids

    async def _insert_chunk(self, rows: list[dict[str, Any]]) -> list[int]:
        result = await self._pool.fetch(
            """INSERT INTO call_bot.contacts
               (name, city, age, height, weight,
                children_count, cesarean_count, blood_type)
               SELECT * FROM unnest(
                   $1::text[], $2::text[], $3::int[], $4::int[],
                   $5::int[], $6::int[], $7::int[], $8::text[]
               )
               RETURNING id""",
            [r.get("name") for r in rows],
            [r.get("city") for r in rows],
            [r.get("age") for r in rows],
            [r.get("height") for r in rows],
            [r.get("weight") for r in rows],
            [r.get("children_count") for r in rows],
            [r.get("cesarean_count") for r in rows],
            [r.get("blood_type") for r in rows],
        )
        return [row["id"] for row in result]

    async def apply_disposition(
        self,
        contact_id: int,
        *,
        status: str,
        disposition: str,
        disposition_by: int,
        increment_streak: bool = False,
        reset_streak: bool = False,
    ) -> int:
        streak = await self._pool.fetchval(
            "SELECT call_bot.apply_disposition($1, $2, $3, $4, $5, $6)",
            contact_id,
            status,
            disposition,
            disposition_by,
            increment_streak,
            reset_streak,
        )
        logger.info(
            "disposition_applied",
            contact_id=contact_id,
            status=status,
            disposition=disposition,
            streak=streak,
        )
        if not isinstance(streak, int):
            logger.error(
                "apply_disposition_unexpected_return",
                contact_id=contact_id,
                streak_value=streak,
                streak_type=type(streak).__name__,
            )
            return 0
        return streak

    async def move_to_trash(
        self,
        contact_id: int,
        *,
        trash_reason: str,
        trashed_by: int,
    ) -> None:
        await self._pool.execute(
            "SELECT call_bot.move_to_trash($1, $2, $3)",
            contact_id,
            trash_reason,
            trashed_by,
        )
        logger.info("contact_trashed", contact_id=contact_id, reason=trash_reason)

    async def update_fields(self, contact_id: int, fields: dict[str, object]) -> None:
        bad = fields.keys() - self._ALLOWED_COLUMNS
        if bad:
            logger.error("forbidden_columns_rejected", bad=bad)
            msg = f"Forbidden columns: {bad}"
            raise ValueError(msg)
        cols = list(fields.keys())
        vals = list(fields.values())
        set_clause = ", ".join(f"{c} = ${i + 1}" for i, c in enumerate(cols))
        await self._pool.execute(
            f"UPDATE call_bot.contacts SET {set_clause} WHERE id = ${len(cols) + 1}",
            *vals,
            contact_id,
        )
        logger.debug("contact_fields_updated", contact_id=contact_id, fields=cols)

    async def create_contact(
        self,
        *,
        name: str,
        telegram_id: int,
        city: str | None = None,
        age: int | None = None,
        height: int | None = None,
        weight: int | None = None,
        children_count: int | None = None,
        cesarean_count: int | None = None,
        blood_type: str | None = None,
    ) -> int:
        contact_id: int = await self._pool.fetchval(
            """INSERT INTO call_bot.contacts
               (name, city, age, height, weight, children_count,
                cesarean_count, blood_type, status, assigned_to,
                assigned_at, disposition, disposition_at, disposition_by)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8,
                       'assigned', $9, now(), 'manually_added', now(), $9)
               RETURNING id""",
            name,
            city,
            age,
            height,
            weight,
            children_count,
            cesarean_count,
            blood_type,
            telegram_id,
        )
        logger.info(
            "contact_created",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        return contact_id

    async def delete_all(self) -> None:
        await self._pool.execute("DELETE FROM call_bot.contacts")
        logger.debug("contacts_deleted_all")
