"""MirrorEventWriter — the events repo that repaints what it wrote (fix-3 §4.8).

`candidate_events` has three write paths; this is the one every REQUEST-scoped
consumer (handlers, producer tools, services) resolves. A subclass rather than a
delegating wrapper: the DI key set includes the CONCRETE repository, so the one
object handed out must really BE one.

The push is fire-and-forget by construction — the append returns the moment the
row is in, and the repaint happens behind it. A mirror failure can therefore
never fail a committed write.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository

if TYPE_CHECKING:
    from collections.abc import Sequence

    import asyncpg

    from apps.potential.models.enums import EventType
    from apps.potential.services.mirror import MirrorService


class MirrorEventWriter(CandidateEventsRepository):
    """The candidate-events repository that repaints what it wrote."""

    __slots__ = ("_mirror",)

    def __init__(self, pool: asyncpg.Pool, *, mirror: MirrorService) -> None:
        super().__init__(pool)
        self._mirror = mirror

    async def append(
        self,
        *,
        contact_id: int,
        event_type: EventType,
        payload: dict[str, Any],
        created_by: int | None,
    ) -> int:
        """Append the event, then repaint whoever is looking at her."""
        event_id = await super().append(
            contact_id=contact_id,
            event_type=event_type,
            payload=payload,
            created_by=created_by,
        )
        self._mirror.fire(contact_id, event_type.value, payload)
        return event_id

    async def append_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        contact_id: int,
        event_type: EventType,
        payload: dict[str, Any],
        created_by: int | None,
    ) -> int:
        """Append inside the CALLER's transaction, then repaint."""
        event_id = await super().append_on_conn(
            conn,
            contact_id=contact_id,
            event_type=event_type,
            payload=payload,
            created_by=created_by,
        )
        # The transaction is the CALLER's, so this fires before its commit. The
        # push is a background task that re-reads state when it runs, and the
        # render is idempotent — a repaint that lands a moment early simply
        # reads the pre-commit state and the next event repaints it again.
        self._mirror.fire(contact_id, event_type.value, payload)
        return event_id

    async def append_many(self, events: Sequence[dict[str, Any]]) -> list[int]:
        """Append the batch, then repaint once per girl it touched."""
        ids = await super().append_many(events)
        for event in events:
            contact_id = event.get("contact_id")
            event_type = event.get("event_type")
            if contact_id is None or event_type is None:
                continue
            self._mirror.fire(
                int(contact_id),
                getattr(event_type, "value", str(event_type)),
                dict(event.get("payload") or {}),
            )
        return ids
