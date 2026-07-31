"""ContactPhone repository — data access for call_bot.contact_phones via asyncpg."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

import asyncpg
import structlog

from apps.call_bot.models.archive_history import ArchiveHistory
from apps.call_bot.models.contact_phone import ContactPhone
from apps.call_bot.models.history_entry import (
    HISTORY_TRASH_REASONS,
    HistoryEntry,
    HistoryEntryKind,
)
from apps.call_bot.models.live_card import LiveCardByDigits
from apps.call_bot.repositories.protocols import PhoneRow
from libs.models.trash_reasons import PipelineTrashReason

logger = structlog.get_logger(__name__)

# The phone IDENTITY of this codebase (migration 014's key, indexed by 025):
# digits only, so a row stored as «+998…» and one stored as «998…» are the same
# number. Every phone lookup uses it — an exact-string compare is the bug that
# let the twins in.
_DIGITS: Final = r"regexp_replace(cp.phone, '\D', '', 'g')"

_LIVE_CARDS_BY_DIGITS_SQL: Final = f"""
    SELECT {_DIGITS} AS digits_key,
           c.id AS contact_id,
           c.status,
           c.assigned_to,
           m.pseudonym,
           c.pipeline_added_at
    FROM call_bot.contact_phones cp
    JOIN call_bot.contacts c ON c.id = cp.contact_id
    LEFT JOIN call_bot.managers m ON m.telegram_id = c.assigned_to
    WHERE {_DIGITS} = ANY($1::text[])
    ORDER BY c.id DESC
"""


_PHONE_HISTORY_SQL: Final = r"""
    WITH matched AS (
        SELECT DISTINCT ct.trash_id,
               ct.id AS contact_number,
               ct.trash_reason,
               ct.trashed_at
        FROM call_bot.contact_phones_trash cp
        JOIN call_bot.contacts_trash ct ON ct.trash_id = cp.contact_trash_id
        WHERE regexp_replace(cp.phone, '\D', '', 'g') = ANY($1::text[])
          AND ct.trash_reason = ANY($2::text[])
          AND ct.trashed_at IS NOT NULL
    )
    SELECT m.trash_reason,
           m.trashed_at,
           ce.full_ru,
           ce.full_uz,
           ce.criteria_matched
    FROM matched m
    LEFT JOIN LATERAL (
        SELECT e.payload->>'full_ru'          AS full_ru,
               e.payload->>'full_uz'          AS full_uz,
               e.payload->'criteria_matched'  AS criteria_matched
        FROM call_bot.candidate_events e
        WHERE e.contact_id = m.contact_number
          AND e.event_type = 'contact_archived'
        ORDER BY e.created_at DESC
        LIMIT 1
    ) ce ON true
    ORDER BY m.trashed_at ASC, m.trash_id ASC
"""


def _history_entry(row: asyncpg.Record) -> HistoryEntry:
    """One trash row + its archive event, classified into a render kind."""
    reason = row["trash_reason"]
    if reason != PipelineTrashReason.ARCHIVED_BY_MANAGER.value:
        return HistoryEntry(
            happened_at=row["trashed_at"],
            kind=HistoryEntryKind.DISPOSITION,
            disposition=reason,
            criteria=(),
            full_ru="",
            full_uz="",
        )
    criteria = tuple(row["criteria_matched"] or ())
    full_ru = row["full_ru"] or ""
    full_uz = row["full_uz"] or ""
    if criteria:
        kind = HistoryEntryKind.ARCHIVE_CRITERIA
    elif full_ru or full_uz:
        kind = HistoryEntryKind.ARCHIVE_TEXT
    else:
        kind = HistoryEntryKind.ARCHIVE_BARE
    return HistoryEntry(
        happened_at=row["trashed_at"],
        kind=kind,
        disposition=None,
        criteria=criteria,
        full_ru=full_ru,
        full_uz=full_uz,
    )


def _live_cards(rows: list[asyncpg.Record]) -> list[LiveCardByDigits]:
    return [
        LiveCardByDigits(
            digits_key=r["digits_key"],
            contact_id=int(r["contact_id"]),
            status=r["status"],
            assigned_to=r["assigned_to"],
            pseudonym=r["pseudonym"],
            pipeline_added_at=r["pipeline_added_at"],
        )
        for r in rows
    ]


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

    async def find_live_cards_by_digits(
        self, digits: Sequence[str]
    ) -> list[LiveCardByDigits]:
        """Every LIVE card owning any of these digit keys, newest card first."""
        if not digits:
            return []
        rows = await self._pool.fetch(_LIVE_CARDS_BY_DIGITS_SQL, list(digits))
        logger.debug("live_cards_by_digits", keys=len(digits), found=len(rows))
        return _live_cards(rows)

    async def find_live_cards_by_digits_on_conn(
        self, conn: asyncpg.Connection, digits: Sequence[str]
    ) -> list[LiveCardByDigits]:
        """The in-transaction twin — the save-side guard reads through this."""
        if not digits:
            return []
        rows = await conn.fetch(_LIVE_CARDS_BY_DIGITS_SQL, list(digits))
        return _live_cards(rows)

    async def find_trashed_by_digits_on_conn(
        self, conn: asyncpg.Connection, digits: Sequence[str]
    ) -> int | None:
        """The newest TRASHED contact number owning any of these digit keys.

        A trashed card is never adopted — LOCKED §10 gives the number a NEW card
        beside it — so the caller only needs the id for the log line.
        """
        if not digits:
            return None
        trashed_id: int | None = await conn.fetchval(
            r"""SELECT ct.id
                FROM call_bot.contact_phones_trash cp
                JOIN call_bot.contacts_trash ct ON ct.trash_id = cp.contact_trash_id
                WHERE regexp_replace(cp.phone, '\D', '', 'g') = ANY($1::text[])
                ORDER BY ct.trashed_at DESC NULLS LAST, ct.trash_id DESC
                LIMIT 1""",
            list(digits),
        )
        return trashed_id

    async def get_phone_history(self, digits: Sequence[str]) -> list[HistoryEntry]:
        """This number's past, oldest first — ONLY what LOCKED §11 admits.

        The inclusion list is enforced in SQL (`HISTORY_TRASH_REASONS`), so a
        return-to-queue or a not-reached disposition can never reach the screen.
        Each trash row is joined to its newest `contact_archived` event by the
        PRESERVED contact number (`contacts_trash.id`, which is what
        `candidate_events.contact_id` holds), the same shape
        `get_archive_history_by_contact` uses. Rows with no `trashed_at` are
        skipped: an entry that cannot be dated has no line in the block.
        """
        if not digits:
            return []
        rows = await self._pool.fetch(
            _PHONE_HISTORY_SQL, list(digits), list(HISTORY_TRASH_REASONS)
        )
        logger.debug("phone_history_read", keys=len(digits), entries=len(rows))
        return [_history_entry(r) for r in rows]

    async def get_by_contact_id_on_conn(
        self, conn: asyncpg.Connection, contact_id: int
    ) -> list[ContactPhone]:
        """This card's phones, read inside the caller's transaction (adopt-merge)."""
        rows = await conn.fetch(
            """SELECT * FROM call_bot.contact_phones
               WHERE contact_id = $1
               ORDER BY is_primary DESC, id""",
            contact_id,
        )
        return [ContactPhone.model_validate(dict(r)) for r in rows]
