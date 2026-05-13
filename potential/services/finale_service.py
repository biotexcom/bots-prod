"""FinaleService — transactional write of `contact_joined_program`.

Phase S6 Phase 6: persists the `[✅ Попала в программу]` finalization in a
single transaction:
  1. INSERT a `contact_joined_program` event into `candidate_events`.
  2. UPDATE `call_bot.contacts`: status='in_program', in_program_at=now().

Stale-keyboard re-check: `compute_finale_preconditions` runs against fresh
events BEFORE opening the transaction. Catches the case where the trainee
opened the sub-card with `met=True`, then a treatment_needed verdict landed
(via another browser/tab/bot restart), then she clicks `[✅ Попала]` —
preconditions now `met=False`, raise `FinalePreconditionsNotMet` so the
handler shows a "already done" toast.

DB-level dedup: a partial unique index `idx_unique_contact_joined_program`
(see `db/migrations/potential/002_unique_finalization.sql`) guarantees only
ONE `contact_joined_program` event per contact_id. A double-tap that races
past the precondition re-check still trips the unique constraint —
`asyncpg.UniqueViolationError` is also translated to
`FinalePreconditionsNotMet` (treat as "already finalized").

Errors:
  - `asyncpg.UniqueViolationError` → `FinalePreconditionsNotMet` (user-error
    semantics: stale keyboard, no infra incident).
  - any other `asyncpg.PostgresError` / `asyncpg.InterfaceError` → translated
    at the OUTER boundary as `FinaleWriteError` (handler shows retry toast).
  - We deliberately do NOT catch inside the `conn.transaction()` body — that
    would suppress the rollback (try-except finding H3, anti-patterns NO-list).

`mark_not_joined_program` is NOT in this phase — Phase 7 adds it.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Any

import asyncpg
import structlog

from potential.errors import FinalePreconditionsNotMet, FinaleWriteError
from potential.models.enums import EventType
from potential.services.track_state.finale_preconditions import (
    compute_finale_preconditions,
)

if TYPE_CHECKING:
    from call_bot.repositories.protocols import ContactInProgramWriter
    from potential.repositories.candidate_events_repo import (
        CandidateEventsRepository,
    )

logger = structlog.get_logger(__name__)


class FinaleService:
    """Track-finalization writes for the [🏁 Финал] sub-card (Phase S6.6/7).

    Injected via `FinaleServiceProvider` (REQUEST scope). Takes the concrete
    `CandidateEventsRepository` directly because it needs BOTH `EventReader`
    (precondition fetch) AND `EventWriterOnConn` (transactional INSERT) —
    aliasing as a single Protocol that bundles the two would explode the
    Protocol surface for one consumer (see provider docstring).
    """

    __slots__ = ("_contacts", "_events", "_pool")

    def __init__(
        self,
        *,
        pool: asyncpg.Pool,
        events: CandidateEventsRepository,
        contacts: ContactInProgramWriter,
    ) -> None:
        self._pool = pool
        self._events = events
        self._contacts = contacts

    async def mark_joined_program(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_coke_event_id: int,
        previous_analysis_event_id: int,
        joined_date: date | None = None,
    ) -> int:
        """Atomically persist the `[✅ Попала в программу]` finalization.

        Returns the new event id. Raises `FinalePreconditionsNotMet` if the
        contact is already finalized OR preconditions flipped to met=False
        between sub-card render and click. Raises `FinaleWriteError` for any
        other DB failure (caller shows retry toast + logs exception).
        """
        # 1. Fresh precondition re-check (anti-staleness defense).
        events = await self._events.get_for_contact(contact_id)
        preconditions = compute_finale_preconditions(events)
        logger.debug(
            "finale_preconditions_checked",
            contact_id=contact_id,
            met=preconditions.met,
        )
        if not preconditions.met:
            logger.info(
                "contact_joined_program_blocked_stale_preconditions",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            raise FinalePreconditionsNotMet(
                f"finale preconditions not met for contact_id={contact_id}",
            )

        # 2. Build payload from CALLER-supplied event ids — these were resolved
        # at sub-card-render time and should match what we just re-fetched.
        # Trust the caller; the precondition re-check above already proved the
        # contact is finalize-eligible.
        payload: dict[str, Any] = {
            "reason_code": "joined",
            "previous_coke_event_id": previous_coke_event_id,
            "previous_analysis_event_id": previous_analysis_event_id,
        }
        if joined_date is not None:
            payload["joined_date"] = joined_date.isoformat()

        logger.info(
            "contact_joined_program_txn_started",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        # 3. Transactional write. NEVER catch inside the txn body — that would
        # suppress rollback. Catch at the outer boundary only.
        try:
            async with self._pool.acquire() as conn, conn.transaction():
                eid = await self._events.append_on_conn(
                    conn,
                    contact_id=contact_id,
                    event_type=EventType.CONTACT_JOINED_PROGRAM,
                    payload=payload,
                    created_by=telegram_id,
                )
                await self._contacts.mark_in_program_on_conn(conn, contact_id)
        except asyncpg.UniqueViolationError as e:
            # Partial unique index `idx_unique_contact_joined_program` tripped
            # — another tap (or cross-bot retry) already wrote the terminal
            # event. Treat as user-error: stale keyboard, show "already done".
            logger.info(
                "contact_joined_program_already_finalized",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            raise FinalePreconditionsNotMet(
                f"contact_id={contact_id} already in program",
            ) from e
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as e:
            # Outer-boundary translation; rollback already happened inside the
            # transaction context manager.
            raise FinaleWriteError(
                f"contact_joined_program txn failed: {e!s}",
            ) from e

        logger.info(
            "contact_joined_program_txn_committed",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def mark_not_joined_program(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        """Atomically persist the `[🏁❌ Не попала в программу]` finalization.

        Phase S6 Phase 7. Per `docs/potential/final-flow.md` Ветка B:
        `contacts.status` is NOT modified — only the
        `CONTACT_NOT_JOINED_PROGRAM` event is written. `compute_card_mode`
        observes the new event on the next render and flips the card to
        Mode 5 (NOT_JOINED). Single-event write — no transaction needed.

        Returns the new event id. Raises `FinaleWriteError` for any DB failure
        (caller shows retry toast + logs exception).
        """
        try:
            eid = await self._events.append(
                contact_id=contact_id,
                event_type=EventType.CONTACT_NOT_JOINED_PROGRAM,
                payload={
                    "reason_code": "not_joined",
                    "short_ru": short_ru,
                    "short_uz": short_uz,
                    "full_ru": full_ru or short_ru,
                    "full_uz": full_uz or short_uz,
                    "original_lang": original_lang,
                    "normalized_by_llm": normalized_by_llm,
                },
                created_by=telegram_id,
            )
        except asyncpg.UniqueViolationError as e:
            # Partial UNIQUE index trip: another tap already wrote the
            # terminal event. Treat as user-error (stale keyboard) — handler
            # surfaces "already done" toast, no retry. Mirrors
            # mark_joined_program's UniqueViolation handling.
            logger.info(
                "contact_not_joined_program_already_finalized",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            raise FinalePreconditionsNotMet(
                f"contact_id={contact_id} already not_joined_program",
            ) from e
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as e:
            raise FinaleWriteError(
                f"contact_not_joined_program write failed: {e!s}",
            ) from e

        logger.info(
            "contact_not_joined_program_txn_committed",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid
