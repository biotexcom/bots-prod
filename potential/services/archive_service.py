"""ArchiveService — transactional write of `contact_archived` finalization.

Phase S6 Phase 8: persists the `[🗑 В архив]` finalization in a single
transaction:
  1. INSERT a `contact_archived` event into `candidate_events`.
  2. UPDATE `call_bot.contacts`: status='archived', archived_at=now().
  3. RPC `call_bot.move_to_trash` — copy row to `contacts_trash` (preserving
     id per migration 005, no CASCADE on `candidate_events.contact_id` so the
     candidate history survives the trash-table copy + DELETE) and DELETE
     from `contacts`.

DB-level dedup: a partial unique index `idx_unique_contact_archived`
(see `db/migrations/potential/002_unique_finalization.sql`) guarantees only
ONE `contact_archived` event per contact_id. A double-tap that races past the
keyboard guard still trips the unique constraint —
`asyncpg.UniqueViolationError` is translated to `ArchiveWriteError` here so
the handler shows a "already archived" toast.

Errors:
  - `asyncpg.UniqueViolationError` → `ArchiveWriteError("contact already
    archived")` (caller maps to a bilingual "already archived" toast).
  - any other `asyncpg.PostgresError` / `asyncpg.InterfaceError` → translated
    at the OUTER boundary as `ArchiveWriteError("archive txn failed")`
    (handler shows retry toast + log).
  - We deliberately do NOT catch inside the `conn.transaction()` body — that
    would suppress the rollback (try-except finding H3, anti-patterns NO-list).

`criteria_matched` is typed as `Sequence[str]` (read-only contract) and
materialized as `list(...)` for JSONB persistence.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

import asyncpg
import structlog

from potential.errors import ArchiveWriteError
from potential.models.enums import EventType

if TYPE_CHECKING:
    from call_bot.repositories.protocols import ContactArchiveWriter
    from potential.repositories.candidate_events_repo import (
        CandidateEventsRepository,
    )

logger = structlog.get_logger(__name__)


class ArchiveService:
    """Atomic archive finalization for the `[🗑 В архив]` flow (Phase S6.8).

    Injected via `ArchiveServiceProvider` (REQUEST scope). Takes the concrete
    `CandidateEventsRepository` because it needs `EventWriterOnConn.append_on_conn`
    AND the service stays narrowly scoped to one consumer (handler entry +
    sub-card buttons) — same trade-off as `FinaleService` (see provider doc).
    """

    __slots__ = ("_contacts", "_events", "_pool")

    def __init__(
        self,
        *,
        pool: asyncpg.Pool,
        events: CandidateEventsRepository,
        contacts: ContactArchiveWriter,
    ) -> None:
        self._pool = pool
        self._events = events
        self._contacts = contacts

    async def archive_contact(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        reason_code: str,
        reason_ru: str,
        reason_uz: str,
        criteria_matched: Sequence[str],
        original_lang: str,
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        """Atomically persist the `[🗑 В архив]` finalization. Returns event id.

        `reason_code` ∈ {"auto_criteria", "doctor_reject_reused",
        "manager_custom"} per `docs/potential/archive-flow.md` §"События в БД".
        `criteria_matched` carries the auto-criteria codes that matched (empty
        list for non-auto paths).
        """
        payload: dict[str, Any] = {
            "reason_code": reason_code,
            "reason_ru": reason_ru,
            "reason_uz": reason_uz,
            "short_ru": reason_ru,
            "short_uz": reason_uz,
            "full_ru": full_ru or reason_ru,
            "full_uz": full_uz or reason_uz,
            "criteria_matched": list(criteria_matched),
            "original_lang": original_lang,
            "normalized_by_llm": normalized_by_llm,
        }
        logger.info(
            "contact_archived_txn_started",
            contact_id=contact_id,
            telegram_id=telegram_id,
            reason_code=reason_code,
        )
        try:
            async with self._pool.acquire() as conn, conn.transaction():
                eid = await self._events.append_on_conn(
                    conn,
                    contact_id=contact_id,
                    event_type=EventType.CONTACT_ARCHIVED,
                    payload=payload,
                    created_by=telegram_id,
                )
                await self._contacts.mark_archived_on_conn(conn, contact_id)
                await self._contacts.move_to_trash_on_conn(
                    conn,
                    contact_id,
                    reason="archived_by_manager",
                    by=telegram_id,
                )
        except asyncpg.UniqueViolationError as e:
            # Partial unique index on `contact_archived` event tripped — a
            # concurrent click already persisted the terminal event. Treat as
            # user-error semantics: the trainee will see "already archived".
            logger.info(
                "contact_archived_already_finalized",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            raise ArchiveWriteError("contact already archived") from e
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as e:
            # Outer-boundary translation; rollback already happened inside the
            # transaction context manager.
            raise ArchiveWriteError(f"archive txn failed: {e!s}") from e

        logger.info(
            "contact_archived_txn_committed",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
            reason_code=reason_code,
        )
        return eid
