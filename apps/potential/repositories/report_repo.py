"""One-pull reader for the Потенциальные report: every girl who was in the
pipeline DURING the window — active now, or exited inside it (FIX #5). Grouped
by manager: her current `assigned_to`, OR, when she lost it on the way out (a
returned-to-calling girl has `assigned_to = NULL`), the manager whose exit event
is in the window. A deactivated manager still shows. Archived girls live in
`contacts_trash` (gone from `contacts`); `_archived_in_trash` adds them back —
name/source from the trash, chain + entry date from `candidate_events`, only
`program_type` lost."""

from __future__ import annotations

from datetime import date

import asyncpg

from apps.potential.models.enums import EventType
from apps.potential.models.report import ReportContactRow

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
            WITH exit_mgr AS (
                -- the manager who last archived/returned this contact in the
                -- window — used when she has since lost her assignment (a
                -- returned-to-calling girl has assigned_to = NULL).
                SELECT DISTINCT ON (e.contact_id) e.contact_id, e.created_by
                FROM call_bot.candidate_events e
                WHERE e.event_type = ANY($4::text[])
                  AND e.created_at >= $1
                  AND e.created_at < ($2::date + 1)
                ORDER BY e.contact_id, e.created_at DESC
            )
            SELECT c.id, c.name, c.source, c.program_type, c.pipeline_added_at,
                   COALESCE(c.assigned_to, x.created_by) AS assigned_to,
                   c.status,
                   COALESCE(m.pseudonym, mx.pseudonym, $3) AS manager_name
            FROM call_bot.contacts c
            LEFT JOIN exit_mgr x ON x.contact_id = c.id
            LEFT JOIN call_bot.managers m ON m.telegram_id = c.assigned_to
            LEFT JOIN call_bot.managers mx ON mx.telegram_id = x.created_by
            WHERE c.pipeline_added_at IS NOT NULL
              AND (
                    (c.assigned_to IS NOT NULL AND c.status IN ('hot', 'warm'))
                 OR x.contact_id IS NOT NULL  -- exited in the window
                  )
            ORDER BY assigned_to, c.pipeline_added_at DESC, c.id DESC
            """,
            window_start,
            window_end,
            _DASH,
            list(_EXIT_TYPES),
        )
        result = [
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
        result.extend(await self._archived_in_trash(window_start, window_end))
        return result

    async def get_active_manager_names(self) -> list[str]:
        """Pseudonyms of every active pipeline operator (manager/trainee) — the
        roster the counts tool zero-fills, so the assistant resolves a typed
        name and can answer "0". Owner/accountant excluded (not operators).
        Queries the shared call_bot.managers schema via SQL — no call_bot import
        (monorepo boundary)."""
        rows = await self._pool.fetch(
            """
            SELECT pseudonym FROM call_bot.managers
            WHERE is_active = true
              AND role IN ('manager', 'trainee')
              AND pseudonym IS NOT NULL
            ORDER BY pseudonym
            """
        )
        return [r["pseudonym"] for r in rows]

    async def _archived_in_trash(
        self, window_start: date, window_end: date
    ) -> list[ReportContactRow]:
        """Archived girls live in `contacts_trash` (gone from `contacts`). The
        trash keeps name/source/anketa; the chain + the entry date survive in
        `candidate_events`; only `program_type` is lost. Attributed to the
        manager whose archive event is in the window."""
        rows = await self._pool.fetch(
            """
            SELECT DISTINCT ON (t.id)
                   t.id, t.name, t.source, a.created_by AS assigned_to,
                   COALESCE(m.pseudonym, $3) AS manager_name,
                   (SELECT min(e.created_at) FROM call_bot.candidate_events e
                    WHERE e.contact_id = t.id
                      AND e.event_type = 'added_to_pipeline') AS pipeline_added_at
            FROM call_bot.contacts_trash t
            JOIN (
                SELECT DISTINCT ON (contact_id) contact_id, created_by
                FROM call_bot.candidate_events
                WHERE event_type = 'contact_archived'
                  AND created_at >= $1
                  AND created_at < ($2::date + 1)
                ORDER BY contact_id, created_at DESC
            ) a ON a.contact_id = t.id
            LEFT JOIN call_bot.managers m ON m.telegram_id = a.created_by
            ORDER BY t.id, t.trashed_at DESC
            """,
            window_start,
            window_end,
            _DASH,
        )
        return [
            ReportContactRow(
                id=r["id"],
                name=r["name"],
                source=r["source"],
                program_type=None,  # not kept in trash
                pipeline_added_at=r["pipeline_added_at"],
                assigned_to=r["assigned_to"],
                status="archived",
                manager_name=r["manager_name"],
            )
            for r in rows
        ]
