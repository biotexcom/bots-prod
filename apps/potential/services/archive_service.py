"""ArchiveService — transactional write of `contact_archived` finalization.

Phase S6 Phase 8: persists the `[🗑 В архив]` finalization in a single
transaction:
  1. INSERT a `contact_archived` event into `candidate_events`.
  2. UPDATE `call_bot.contacts`: status='archived', archived_at=now().
  3. RPC `call_bot.move_to_trash` — copy row to `contacts_trash` (preserving
     id per migration 005, no CASCADE on `candidate_events.contact_id` so the
     candidate history survives the trash-table copy + DELETE) and DELETE
     from `contacts`.

Dedup is a DOMAIN check, not an index: `ensure_no_terminal_since_last_entry`
refuses an archive that already happened since the girl's LAST
`added_to_pipeline`. The old partial unique index `idx_unique_contact_archived`
said «one archive per life» and was dropped (potential/006, owner 2026-07-30) —
a girl legitimately laps through the pipeline more than once. A double-tap that
races past the keyboard guard now raises `FinalizationRepeatError`, translated
to `ArchiveWriteError` here so the handler shows an "already archived" toast.

Errors:
  - `FinalizationRepeatError` → `ArchiveWriteError("contact already archived")`
    (caller maps to a bilingual "already archived" toast).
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

from apps.potential.errors import ArchiveWriteError, FinalizationRepeatError
from apps.potential.models.enums import EventType
from apps.potential.services.finalization_guard import (
    ensure_no_terminal_since_last_entry,
)
from libs.models.trash_reasons import PipelineTrashReason

if TYPE_CHECKING:
    from apps.potential.repositories.candidate_events_repo import (
        CandidateEventsRepository,
    )
    from libs.repositories.protocols import ContactArchiveWriter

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
            "full_ru": full_ru,
            "full_uz": full_uz,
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
                # The domain replacement for the dropped unique index. It runs
                # BEFORE any row lock; a concurrent double-archive is still
                # safe because the loser's move_to_trash below finds the
                # contact row already gone and the whole txn rolls back.
                ensure_no_terminal_since_last_entry(
                    await self._events.get_for_contact_on_conn(conn, contact_id),
                    event_type=EventType.CONTACT_ARCHIVED,
                    contact_id=contact_id,
                )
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
                    reason=PipelineTrashReason.ARCHIVED_BY_MANAGER.value,
                    by=telegram_id,
                )
        except FinalizationRepeatError as e:
            logger.info(
                "contact_archived_already_finalized",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            raise ArchiveWriteError("contact already archived") from e
        except asyncpg.UniqueViolationError as e:
            # Belt for any OTHER unique index — the «one archive per life» one
            # is dropped (potential/006) and the guard above replaced it.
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
