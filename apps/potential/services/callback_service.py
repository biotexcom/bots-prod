"""ReturnToQueueService — transactional write of `contact_returned_to_queue`.

Phase S6 Phase 9: persists the `[↩️ В обзвон]` finalization in a single
transaction:
  1. INSERT a `contact_returned_to_queue` event into `candidate_events`.
  2. UPDATE `call_bot.contacts`: status (HOT/WARM resolved from the LAST
     `added_to_pipeline`), assigned_to NULL, assigned_at NULL, available_from
     = today + 30 days.

The status comes from the LAST `added_to_pipeline` (not first) so multi-cycle
contacts keep the most recent disposition's HOT/WARM bucket — pre-mortem
MEDIUM#1.

`available_from` lives ONLY on `contacts.available_from` (not in the event
payload) — single source of truth, postgres finding M9.

Errors: any `asyncpg.PostgresError` raised inside the transaction context
manager triggers rollback automatically; the service catches at the OUTER
boundary and re-raises as `CallbackQueueWriteError` so handlers can show a
bilingual toast without coupling to asyncpg specifics. We deliberately do
NOT catch inside the `conn.transaction()` body — that would suppress the
rollback (try-except finding H3, anti-patterns NO-list).

The `_append_event_on_conn` helper inlines the same SQL that
`CandidateEventsRepository.append` uses. We do NOT add an `append_on_conn`
method to the repo here (separate scope per Phase 0): the inline call keeps
this service self-contained until Phase 0 lands the conn-aware variants
across all repos.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import asyncpg
import structlog

from apps.potential.errors import (
    CallbackAlreadyReturned,
    CallbackQueueWriteError,
    FinalizationRepeatError,
)
from apps.potential.models.enums import EventType
from apps.potential.repositories.protocols import EventReader
from apps.potential.services.finalization_guard import (
    ensure_no_terminal_since_last_entry,
)
from libs.core.timezone import business_today

if TYPE_CHECKING:
    from apps.potential.models.candidate_event import CandidateEvent
    from libs.repositories.protocols import ContactReturnToQueueWriter

logger = structlog.get_logger(__name__)

_AVAILABLE_FROM_DAYS: Final[int] = 30
_STATUS_HOT: Final[str] = "hot"
_STATUS_WARM: Final[str] = "warm"

# disposition value (from added_to_pipeline payload) -> contacts.status value.
# Persisted strings; renaming requires a data migration (PM-1).
_DISPOSITION_TO_STATUS: Final[dict[str, str]] = {
    "wants_program": _STATUS_HOT,
    "manually_added": _STATUS_HOT,
    "thinking": _STATUS_WARM,
}


class ReturnToQueueService:
    __slots__ = ("_contacts", "_events", "_pool")

    def __init__(
        self,
        *,
        pool: asyncpg.Pool,
        events: EventReader,
        contacts: ContactReturnToQueueWriter,
    ) -> None:
        self._pool = pool
        self._events = events
        self._contacts = contacts

    async def return_to_queue(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        reason_code: str,
        original_lang: str,
        normalized_by_llm: bool,
        previous_event_id: int | None,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        """Atomically persist the callback finalization. Returns event id."""
        available_from = business_today() + timedelta(days=_AVAILABLE_FROM_DAYS)

        payload: dict[str, Any] = {
            "reason_code": reason_code,
            "full_ru": full_ru,
            "full_uz": full_uz,
            "original_lang": original_lang,
            "normalized_by_llm": normalized_by_llm,
        }
        # `previous_event_id` is meaningful only for `history_last` flows,
        # but we always include it (with `None`) so analytics queries can
        # rely on the key shape. The key is omitted only when truly absent.
        if previous_event_id is not None:
            payload["previous_event_id"] = previous_event_id

        try:
            async with self._pool.acquire() as conn, conn.transaction():
                # The domain replacement for the dropped unique index. It runs
                # INSIDE the transaction, after the row lock, so the check and
                # the write cannot be separated by another tap (design G4).
                await self._contacts.lock_contact_on_conn(conn, contact_id)
                events = await self._events.get_for_contact(contact_id)
                ensure_no_terminal_since_last_entry(
                    events,
                    event_type=EventType.CONTACT_RETURNED_TO_QUEUE,
                    contact_id=contact_id,
                )
                status = _resolve_status_from_last_added(
                    events, contact_id=contact_id
                )
                eid = await _append_event_on_conn(
                    conn,
                    contact_id=contact_id,
                    payload=payload,
                    created_by=telegram_id,
                )
                await self._contacts.return_to_queue_fields_on_conn(
                    conn,
                    contact_id,
                    status=status,
                    available_from=available_from,
                )
        except FinalizationRepeatError as e:
            # The domain guard that replaced the dropped unique index: a stale
            # keyboard tapped twice. Same user-facing outcome as before.
            logger.info(
                "contact_returned_to_queue_already_returned",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            raise CallbackAlreadyReturned(
                f"contact_id={contact_id} already returned_to_queue",
            ) from e
        except asyncpg.UniqueViolationError as e:
            # Belt for any OTHER unique index on candidate_events — the four
            # «one decision per life» ones are dropped (potential/006), so this
            # arm is no longer their catcher.
            logger.info(
                "contact_returned_to_queue_already_returned",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            raise CallbackAlreadyReturned(
                f"contact_id={contact_id} already returned_to_queue",
            ) from e
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as e:
            # Outer-boundary translation; rollback already happened inside the
            # transaction context manager.
            raise CallbackQueueWriteError(
                f"return_to_queue txn failed: {e!s}",
            ) from e

        logger.info(
            "contact_returned_to_queue_txn_committed",
            contact_id=contact_id,
            event_id=eid,
            available_from_iso=available_from.isoformat(),
            new_status=status,
        )
        return eid


async def _append_event_on_conn(
    conn: asyncpg.Connection,
    *,
    contact_id: int,
    payload: dict[str, Any],
    created_by: int | None,
) -> int:
    """Inline event-row INSERT, scoped to the open transaction.

    Mirrors `CandidateEventsRepository.append` SQL but accepts an explicit
    `conn`. The repo class does not yet expose a conn-aware variant — Phase 0
    plans `append_on_conn` once we audit all event-write sites. Inlining here
    avoids hijacking the repo for one feature and keeps the service totally
    transactional.
    """
    row = await conn.fetchrow(
        """
        INSERT INTO call_bot.candidate_events
            (contact_id, event_type, payload, created_by)
        VALUES ($1, $2, $3, $4)
        RETURNING id
        """,
        contact_id,
        EventType.CONTACT_RETURNED_TO_QUEUE.value,
        payload,
        created_by,
    )
    assert row is not None
    return int(row["id"])


def _resolve_status_from_last_added(
    events: list[CandidateEvent],
    *,
    contact_id: int,
) -> str:
    """Pick HOT/WARM from the LAST `added_to_pipeline` event's disposition.

    Multi-cycle: if the contact was returned-to-queue and re-added, the most
    recent `added_to_pipeline` reflects the latest disposition the obzvon
    trainee chose, which is what we want to honor here.

    Falls back to HOT (most common bucket) when:
      - no `added_to_pipeline` event exists, or
      - the disposition value is missing / unrecognized.

    Logs a warning on fallback so we can detect schema drift offline.
    """
    for ev in reversed(events):
        if ev.event_type != EventType.ADDED_TO_PIPELINE:
            continue
        disposition = ev.payload.get("disposition")
        if not isinstance(disposition, str):
            continue
        mapped = _DISPOSITION_TO_STATUS.get(disposition)
        if mapped is None:
            logger.warning(
                "return_to_queue_status_fallback_unknown_disposition",
                contact_id=contact_id,
                event_id=ev.id,
            )
            return _STATUS_HOT
        return mapped
    logger.warning(
        "return_to_queue_status_fallback_no_added_to_pipeline",
        contact_id=contact_id,
    )
    return _STATUS_HOT
