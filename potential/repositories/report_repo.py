"""One-pull reader for the Потенциальные report: every girl who was in the
pipeline DURING the window — active now, or exited inside it (FIX #5). Grouped
by assigned manager (LEFT JOIN managers; a deactivated manager still shows)."""

from __future__ import annotations

from datetime import date

import asyncpg

from potential.models.enums import EventType
from potential.models.report import ReportContactRow

_EXIT_TYPES: tuple[str, ...] = (
    EventType.CONTACT_ARCHIVED.value,
    EventType.CONTACT_RETURNED_TO_QUEUE.value,
    EventType.CONTACT_REASSIGNED.value,
    EventType.FLOWN.value,
)

_DASH = "—"


class ReportContactsRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def get_report_contacts(
        self, window_start: date, window_end: date
    ) -> list[ReportContactRow]:
        rows = await self._pool.fetch(
            """
            SELECT c.id, c.name, c.source, c.program_type, c.pipeline_added_at,
                   c.assigned_to, c.status,
                   COALESCE(m.pseudonym, $3) AS manager_name
            FROM call_bot.contacts c
            LEFT JOIN call_bot.managers m ON m.telegram_id = c.assigned_to
            WHERE c.assigned_to IS NOT NULL
              AND c.pipeline_added_at IS NOT NULL
              AND (
                    c.status IN ('hot', 'warm')
                 OR EXISTS (
                      SELECT 1 FROM call_bot.candidate_events e
                      WHERE e.contact_id = c.id
                        AND e.event_type = ANY($4::text[])
                        AND e.created_at >= $1
                        AND e.created_at < ($2::date + 1)
                    )
                  )
            ORDER BY c.assigned_to, c.pipeline_added_at DESC, c.id DESC
            """,
            window_start,
            window_end,
            _DASH,
            list(_EXIT_TYPES),
        )
        return [
            ReportContactRow(
                id=r["id"],
                name=r["name"],
                source=r["source"],
                program_type=r["program_type"],
                pipeline_added_at=r["pipeline_added_at"],
                assigned_to=r["assigned_to"],
                status=r["status"],
                manager_name=r["manager_name"],
            )
            for r in rows
        ]
