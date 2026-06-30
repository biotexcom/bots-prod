"""ObzvonGateService — implements the libs ObzvonGateReader.

Folds the trainee's potential roster into a single locked bool and memoises it
in Redis (cache-aside). The obzvon render reads the cached flag O(1); the heavy
fold runs only on obzvon-entry / pipeline-entry / nightly recompute, never on a
UI critical path.

DRY: reuses build_candidate_row + compute_gate_verdict (the SAME fold the list
and card use) — adds zero new track logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import structlog

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.list_page import ContactRow
from apps.potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
)
from apps.potential.repositories.redis_obzvon_lock import RedisObzvonLock
from apps.potential.services.track_state.fold import build_candidate_row
from apps.potential.services.track_state.gate_verdict import (
    GateVerdict,
    compute_gate_verdict,
)
from libs.core.timezone import TASHKENT, business_today

logger = structlog.get_logger(__name__)

# Upper bound for the roster pull — ≤ 100 active contacts per trainee in spec;
# 10000 leaves headroom and matches a plain LIMIT (the partial index covers it).
_ROSTER_LIMIT = 10_000

_BAD: frozenset[GateVerdict] = frozenset({"idle", "overdue", "fresh"})


@dataclass(frozen=True, slots=True)
class GateResult:
    """One roster fold outcome (named fields, not a positional tuple).

    `reason` is a GateVerdict (not a bare str) so the locking vocabulary stays
    closed; `bad_contact_id` / `entered_state_on` are the first bad girl's id and
    her latest-event Tashkent date, both None on a clean roster.
    """

    locked: bool
    reason: GateVerdict
    bad_contact_id: int | None
    roster_size: int
    entered_state_on: date | None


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
            result = await self._compute(telegram_id)
        except (ConnectionError, TimeoutError, OSError):
            logger.exception("obzvon_lock_recompute_failed", manager_id=telegram_id)
            previous = await self._lock_store.get(telegram_id)
            return bool(previous)

        await self._lock_store.set(telegram_id, result.locked)
        entered = result.entered_state_on
        logger.info(
            "obzvon_lock_recomputed",
            manager_id=telegram_id,
            locked=result.locked,
            reason=result.reason,
            roster_size=result.roster_size,
            bad_contact_id=result.bad_contact_id,
            entered_state_on=entered.isoformat() if entered else None,
        )
        return result.locked

    async def _compute(self, telegram_id: int) -> GateResult:
        roster = await self._reader.get_page(
            telegram_id, filter_=None, offset=0, limit=_ROSTER_LIMIT
        )
        if not roster:
            return GateResult(False, "clean", None, 0, None)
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
                return GateResult(True, verdict, cr.id, len(roster), entered_on)
        return GateResult(False, "clean", None, len(roster), None)

    @staticmethod
    def _verdict_for(
        contact: ContactRow, events: list[CandidateEvent], now: date
    ) -> tuple[GateVerdict, date]:
        """Verdict + the girl's latest-event Tashkent date (the grace signal).

        `entered_state_on` is the Tashkent date of `max(created_at)` over her
        events — her latest event of ANY type, used as the proxy for state-entry
        (for a fresh/idle girl it IS her most recent state-entry event; for an
        overdue girl the value is unused). Correct for every entry path (add /
        re-add / reassign / close), unlike `pipeline_added_at` (reassign
        re-stamps the event, not the column). Defensive `default=None` → `now`
        (a girl with no history can never lock).
        """
        last_event = max((e.created_at for e in events), default=None)
        entered_state_on = last_event.astimezone(TASHKENT).date() if last_event else now
        row = build_candidate_row(contact, events, now=now)
        return compute_gate_verdict(row, now, entered_state_on), entered_state_on
