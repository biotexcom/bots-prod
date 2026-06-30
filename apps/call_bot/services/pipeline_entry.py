"""PipelineEntryService — the single owner of the (event + marker) pair.

Both pipeline entry points (call-flow disposition, Mini-App form) call
`record_on_conn` INSIDE their own transaction so the `added_to_pipeline`
event and the `contacts.pipeline_added_at` marker are always written
together — never again a `hot` status without the marker (the exact bug).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    import asyncpg

    from apps.call_bot.repositories.protocols import ContactPipelineMarker
    from libs.repositories.protocols import PipelineEntryWriter

logger = structlog.get_logger(__name__)


class PipelineEntryService:
    __slots__ = ("_contacts", "_pipeline_writer")

    def __init__(
        self,
        *,
        pipeline_writer: PipelineEntryWriter,
        contacts: ContactPipelineMarker,
    ) -> None:
        self._pipeline_writer = pipeline_writer
        self._contacts = contacts

    async def record_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        contact_id: int,
        disposition: str,
        telegram_id: int,
        source: str,
    ) -> int:
        """Write the pipeline event + marker on the caller's connection.

        Caller owns the transaction lifecycle. Errors propagate so the
        enclosing `conn.transaction()` rolls back BOTH writes. Returns the
        event id. `source` (`disposition` | `webapp`) tags which entry point
        triggered the write so the two paths are distinguishable in analytics.
        """
        logger.info(
            "pipeline_entry_started",
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            source=source,
        )
        event_id = await self._pipeline_writer.add_to_pipeline_on_conn(
            conn, contact_id=contact_id, disposition=disposition, created_by=telegram_id
        )
        await self._contacts.set_pipeline_added_at_on_conn(conn, contact_id)
        logger.info(
            "pipeline_entry_added",
            contact_id=contact_id,
            disposition=disposition,
            event_id=event_id,
            source=source,
        )
        return event_id
