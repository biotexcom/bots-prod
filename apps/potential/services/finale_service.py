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

Dedup is a DOMAIN check, not an index: `ensure_no_terminal_since_last_entry`
refuses a join that already happened since the girl's LAST
`added_to_pipeline`. The old partial unique index
`idx_unique_contact_joined_program` said «one join per life» and was dropped
(potential/006, owner 2026-07-30). A double-tap that races past the
precondition re-check raises `FinalizationRepeatError`, translated to
`FinalePreconditionsNotMet` (treat as "already finalized").

Errors:
  - `FinalizationRepeatError` → `FinalePreconditionsNotMet` (user-error
    semantics: stale keyboard, no infra incident).
  - any other `asyncpg.PostgresError` / `asyncpg.InterfaceError` → translated
    at the OUTER boundary as `FinaleWriteError` (handler shows retry toast).
  - We deliberately do NOT catch inside the `conn.transaction()` body — that
    would suppress the rollback (try-except finding H3, anti-patterns NO-list).
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Any

import asyncpg
import structlog

from apps.potential.errors import (
    FinalePreconditionsNotMet,
    FinaleWriteError,
    FinalizationRepeatError,
)
from apps.potential.models.enums import EventType
from apps.potential.services.finalization_guard import (
    ensure_no_terminal_since_last_entry,
)
from apps.potential.services.track_state.finale_preconditions import (
    compute_finale_preconditions,
)

if TYPE_CHECKING:
    from apps.potential.repositories.candidate_events_repo import (
        CandidateEventsRepository,
    )
    from libs.repositories.protocols import ContactInProgramWriter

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
                # The domain replacement for the dropped unique index. The row
                # lock BEFORE the events read closes the check-then-act window
                # (design G4) — mark_in_program_on_conn is a blind UPDATE, so
                # unlike archive nothing downstream would fail the loser.
                await self._contacts.lock_contact_on_conn(conn, contact_id)
                ensure_no_terminal_since_last_entry(
                    await self._events.get_for_contact_on_conn(conn, contact_id),
                    event_type=EventType.CONTACT_JOINED_PROGRAM,
                    contact_id=contact_id,
                )
                eid = await self._events.append_on_conn(
                    conn,
                    contact_id=contact_id,
                    event_type=EventType.CONTACT_JOINED_PROGRAM,
                    payload=payload,
                    created_by=telegram_id,
                )
                await self._contacts.mark_in_program_on_conn(conn, contact_id)
        except FinalizationRepeatError as e:
            logger.info(
                "contact_joined_program_already_finalized",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            raise FinalePreconditionsNotMet(
                f"contact_id={contact_id} already in program",
            ) from e
        except asyncpg.UniqueViolationError as e:
            # Belt for any OTHER unique index — «one join per life» is dropped
            # (potential/006) and the guard above replaced it.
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
