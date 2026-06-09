"""ObzvonGateService — implements the libs ObzvonGateReader.

Folds the trainee's potential roster into a single locked bool and memoises it
in Redis (cache-aside). The obzvon render reads the cached flag O(1); the heavy
fold runs only on obzvon-entry / pipeline-entry / nightly recompute, never on a
UI critical path.

DRY: reuses build_candidate_row + compute_gate_verdict (the SAME fold the list
and card use) — adds zero new track logic.
"""

from __future__ import annotations

from datetime import date

import structlog

from libs.common.timezone import TASHKENT, business_today
from potential.models.candidate_event import CandidateEvent
from potential.models.list_page import ContactRow
from potential.repositories.protocols import ContactPotentialReader, EventBulkReader
from potential.repositories.redis_obzvon_lock import RedisObzvonLock
from potential.services.track_state.fold import build_candidate_row
from potential.services.track_state.gate_verdict import (
    GateVerdict,
    compute_gate_verdict,
)

logger = structlog.get_logger(__name__)

# Upper bound for the roster pull — ≤ 100 active contacts per trainee in spec;
# 10000 leaves headroom and matches a plain LIMIT (the partial index covers it).
_ROSTER_LIMIT = 10_000

_BAD: frozenset[GateVerdict] = frozenset({"idle", "overdue", "fresh"})


class ObzvonGateService:
    """Roster fold → locked bool, Redis-cached. Implements libs ObzvonGateReader."""

    __slots__ = ("_events", "_lock_store", "_reader")

    def __init__(
        self,
        *,
        reader: ContactPotentialReader,
        events: EventBulkReader,
        lock_store: RedisObzvonLock,
    ) -> None:
        self._reader = reader
        self._events = events
        self._lock_store = lock_store

    async def is_obzvon_locked(self, telegram_id: int) -> bool:
        """O(1) cached read. Cold cache (None) → unlocked (edge j)."""
        cached = await self._lock_store.get(telegram_id)
        return bool(cached)

    async def recompute(self, telegram_id: int) -> bool:
        """Fold the roster, refresh the cache, return the new flag.

        Fail-open on INFRA errors only: a transient DB/Redis blip keeps the
        PREVIOUS cached flag and logs (→ error topic) — never hard-lock the
        obzvon screen on a blip (edge i; graceful degradation, error-handling.md
        §5). The except is NARROW so a genuine fold bug propagates (and surfaces
        in the error topic via the fire-and-forget done-callback / sweep
        per-trainee except), not swallowed.
        """
        try:
            locked, reason, bad_id, roster_size, entered_on = await self._compute(
                telegram_id
            )
        except (ConnectionError, TimeoutError, OSError):
            logger.exception("obzvon_lock_recompute_failed", manager_id=telegram_id)
            previous = await self._lock_store.get(telegram_id)
            return bool(previous)

        await self._lock_store.set(telegram_id, locked)
        logger.info(
            "obzvon_lock_recomputed",
            manager_id=telegram_id,
            locked=locked,
            reason=reason,
            roster_size=roster_size,
            bad_contact_id=bad_id,
            entered_state_on=entered_on.isoformat() if entered_on else None,
        )
        return locked

    async def _compute(
        self, telegram_id: int
    ) -> tuple[bool, str, int | None, int, date | None]:
        roster = await self._reader.get_page(
            telegram_id, filter_=None, offset=0, limit=_ROSTER_LIMIT
        )
        if not roster:
            return False, "clean", None, 0, None
        events = await self._events.get_batch_for_contacts([r.id for r in roster])
        now: date = business_today()
        for cr in roster:
            try:
                verdict, entered_on = self._verdict_for(cr, events.get(cr.id, []), now)
            except (ValueError, KeyError):
                # One corrupt-payload contact must NOT wedge the lock: the list
                # silently drops such a row (ListPageService._safe_build_candidate_row),
                # so the gate must not lock on a row the list won't even show, and
                # recompute must still complete so a locked flag can clear. NARROW
                # except (date parse / missing key) — a genuine fold bug still
                # propagates; surfaced to the error topic via logger.exception.
                logger.exception(
                    "obzvon_gate_fold_failed",
                    manager_id=telegram_id,
                    contact_id=cr.id,
                )
                continue
            if verdict in _BAD:
                return True, verdict, cr.id, len(roster), entered_on
        return False, "clean", None, len(roster), None

    @staticmethod
    def _verdict_for(
        contact: ContactRow, events: list[CandidateEvent], now: date
    ) -> tuple[GateVerdict, date]:
        """Verdict + the girl's latest-event Tashkent date (the grace signal).

        `entered_state_on` is the Tashkent date of `max(created_at)` over her
        events — correct for every entry path (add / re-add / reassign / close),
        unlike `pipeline_added_at` (reassign re-stamps the event, not the column).
        Defensive `default=None` → `now` (a girl with no history can never lock).
        """
        last_event = max((e.created_at for e in events), default=None)
        entered_state_on = last_event.astimezone(TASHKENT).date() if last_event else now
        row = build_candidate_row(contact, events, now=now)
        return compute_gate_verdict(row, now, entered_state_on), entered_state_on
