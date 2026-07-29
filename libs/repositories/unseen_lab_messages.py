"""UnseenLabCounts — the 💎 tab badge source (1d Task 22 / §D-4.8, C7; f7 +doctor).

Lives in `libs/` because the CONSUMER is call_bot's `MainMessageService`
(the anchor tab row) while the data is potential-domain events — the same
shared-schema precedent as other cross-project readers here. Pure SQL over
the `partner-msgs` partial index (mig potential/003); fold-equivalent
semantics to the legacy `unread_partner_message_events` pass (girl counts
while she has a lab-direction message newer than her latest seen-marker).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import asyncpg
import structlog

logger = structlog.get_logger(__name__)

# CTE form (the plan's HAVING sketch cannot compare a row to an aggregate of
# the same grouping): max seen id per girl+section first, the per-item seen ids
# next (f7 Clarify 1), then count partner messages newer than the watermark and
# not item-seen. f7: the DOCTOR section (doctor_message direction='doctor')
# joins the lab one — a girl counts once whichever section is unread.
_SQL = """
WITH seen AS (
    SELECT e.contact_id,
           e.payload->>'section' AS section,
           max((e.payload->>'up_to_event_id')::bigint) AS up_to
    FROM call_bot.candidate_events e
    WHERE e.event_type = 'partner_messages_seen'
      AND e.payload->>'section' IN ('analyses', 'doctor')
      AND e.payload ? 'up_to_event_id'
    GROUP BY e.contact_id, e.payload->>'section'
),
item_seen AS (
    SELECT e.contact_id,
           e.payload->>'section' AS section,
           (jsonb_array_elements_text(e.payload->'seen_event_ids'))::bigint AS ev_id
    FROM call_bot.candidate_events e
    WHERE e.event_type = 'partner_messages_seen'
      AND e.payload ? 'seen_event_ids'
)
SELECT count(DISTINCT e.contact_id)
FROM call_bot.candidate_events e
JOIN call_bot.contacts c ON c.id = e.contact_id
LEFT JOIN seen s
    ON s.contact_id = e.contact_id AND s.section = e.payload->>'section'
WHERE c.assigned_to = $1
  AND (
        (e.event_type = 'lab_message'
         AND e.payload->>'direction' = 'lab'
         AND e.payload->>'section' = 'analyses')
     OR (e.event_type = 'doctor_message'
         AND e.payload->>'direction' = 'doctor'
         AND e.payload->>'section' = 'doctor')
  )
  AND e.id > coalesce(s.up_to, 0)
  AND NOT EXISTS (
        SELECT 1 FROM item_seen i
        WHERE i.contact_id = e.contact_id
          AND i.section = e.payload->>'section'
          AND i.ev_id = e.id
  )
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
