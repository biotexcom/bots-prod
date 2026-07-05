"""UnseenLabCounts — the 💎 tab badge source (1d Task 22 / §D-4.8, C7).

Lives in `libs/` because the CONSUMER is call_bot's `MainMessageService`
(the anchor tab row) while the data is potential-domain events — the same
shared-schema precedent as other cross-project readers here. Pure SQL over
the `partner-msgs` partial index (mig potential/003); fold-equivalent
semantics to `compute_unseen_lab_msgs` (girl counts while she has a
lab-direction message newer than her latest seen-marker).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import asyncpg
import structlog

logger = structlog.get_logger(__name__)

# CTE form (the plan's HAVING sketch cannot compare a row to an aggregate of
# the same grouping): max seen id per girl first, then count newer lab msgs.
_SQL = """
WITH seen AS (
    SELECT e.contact_id,
           max((e.payload->>'up_to_event_id')::bigint) AS up_to
    FROM call_bot.candidate_events e
    WHERE e.event_type = 'partner_messages_seen'
      AND e.payload->>'section' = 'analyses'
    GROUP BY e.contact_id
)
SELECT count(DISTINCT e.contact_id)
FROM call_bot.candidate_events e
JOIN call_bot.contacts c ON c.id = e.contact_id
LEFT JOIN seen s ON s.contact_id = e.contact_id
WHERE c.assigned_to = $1
  AND e.event_type = 'lab_message'
  AND e.payload->>'direction' = 'lab'
  AND e.payload->>'section' = 'analyses'
  AND e.id > coalesce(s.up_to, 0)
"""


@runtime_checkable
class UnseenLabCounts(Protocol):
    async def girls_with_unseen(self, manager_id: int) -> int: ...


class PgUnseenLabCounts:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def girls_with_unseen(self, manager_id: int) -> int:
        count: int = await self._pool.fetchval(_SQL, manager_id)
        return count
