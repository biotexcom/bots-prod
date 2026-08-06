"""What a press on the identity confrontation WRITES (queue №3, C19 (a)).

The owner's ruling 2026-08-06: the buttons ARE the manager's answer. A number
press means «this is her» and links that candidate exactly as the brain's
`link_by_passport` does; «✖️ Совпадений нет» refutes EVERY candidate the message
listed, in ONE transaction, so the pair is never re-asked. Answering in WORDS
keeps working through the existing tools — the buttons are the fast lane, not the
only channel.

Posting the confrontation is the third operation here: it marks every listed
candidate PENDING, which is what makes the question visible to the producer's
STATE on every later turn (C19 (b) — she cannot walk past it).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

from apps.potential.models.enums import EventType
from apps.potential.services.identity_search import open_identity_pairs

if TYPE_CHECKING:
    from collections.abc import Sequence

    from apps.potential.models.identity import MatchKey
    from apps.potential.repositories.protocols import (
        EventBulkWriter,
        EventReader,
        EventWriter,
    )

logger = structlog.get_logger(__name__)


class IdentityAnswerService:
    """The three writes the confrontation needs. No rendering, no Telegram."""

    __slots__ = ("_bulk", "_events", "_writer")

    def __init__(
        self,
        *,
        writer: EventWriter,
        bulk: EventBulkWriter,
        events: EventReader,
    ) -> None:
        self._writer = writer
        self._bulk = bulk
        self._events = events

    async def mark_pending(
        self,
        *,
        contact_id: int,
        candidates: Sequence[tuple[int, tuple[MatchKey, ...]]],
        created_by: int,
        dialog_id: int | None = None,
    ) -> None:
        """Every candidate the confrontation LISTS becomes an open question.

        Written at POST time, not when a fresh search runs, so the producer's
        STATE sees it on EVERY following turn — that is the whole mechanism
        behind «она не может пропустить этот ход»."""
        if not candidates:
            return
        await self._bulk.append_many(
            [
                {
                    "contact_id": contact_id,
                    "event_type": EventType.IDENTITY_CHECK_PENDING,
                    "payload": {
                        "dialog_id": dialog_id,  # ф2 two-way link
                        "other_contact_id": other,
                        "matched_on": [str(k) for k in matched_on],
                    },
                    "created_by": created_by,
                }
                for other, matched_on in candidates
            ]
        )
        logger.info(
            "identity_confrontation_pending_marked",
            contact_id=contact_id,
            manager_id=created_by,
            candidates=len(candidates),
        )

    async def link(
        self, *, contact_id: int, other_contact_id: int, created_by: int
    ) -> None:
        """«Это она» — the same CONTACT_LINK_SUSPECTED the brain's
        `link_by_passport` writes, with the same confidence and the same
        confirmed flag, so downstream readers cannot tell the two channels
        apart (C19 (a))."""
        matched_on = await self._matched_on_for(contact_id, other_contact_id)
        await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.CONTACT_LINK_SUSPECTED,
            payload={
                "other_contact_id": other_contact_id,
                "matched_on": [str(k) for k in matched_on],
                "confidence": "partial",
                "confirmed": True,
            },
            created_by=created_by,
        )
        logger.info(
            "identity_confrontation_linked",
            contact_id=contact_id,
            other_contact_id=other_contact_id,
            manager_id=created_by,
        )

    async def refute_all_open(self, *, contact_id: int, created_by: int) -> int:
        """«Совпадений нет» — one IDENTITY_REFUTED per OPEN pair, atomically.

        The list comes from the events, not from the pressed message: the
        confrontation already wrote one pending row per candidate, so the DB
        knows exactly what was asked and a restarted bot answers the same set.
        Returns how many pairs were closed."""
        events = await self._events.get_for_contact(contact_id)
        open_pairs = open_identity_pairs(events)
        if not open_pairs:
            return 0
        matched = _latest_pending(events)
        await self._bulk.append_many(
            [
                {
                    "contact_id": contact_id,
                    "event_type": EventType.IDENTITY_REFUTED,
                    "payload": {
                        "other_contact_id": other,
                        "matched_on": matched.get(other, []),
                    },
                    "created_by": created_by,
                }
                for other in open_pairs
            ]
        )
        logger.info(
            "identity_confrontation_refuted",
            contact_id=contact_id,
            manager_id=created_by,
            pairs=len(open_pairs),
        )
        return len(open_pairs)

    async def _matched_on_for(
        self, contact_id: int, other_contact_id: int
    ) -> list[str]:
        """The keys the confrontation asked about — carried onto the answer so
        the link records WHY it was proposed, exactly as the tool path does."""
        events = await self._events.get_for_contact(contact_id)
        return _latest_pending(events).get(other_contact_id, [])


def _latest_pending(events: Sequence[object]) -> dict[int, list[str]]:
    """`other_contact_id` → the `matched_on` of its NEWEST pending row."""
    out: dict[int, tuple[int, list[str]]] = {}
    for ev in events:
        if getattr(ev, "event_type", None) != EventType.IDENTITY_CHECK_PENDING:
            continue
        payload = getattr(ev, "payload", {})
        other = payload.get("other_contact_id")
        if not isinstance(other, int):
            continue
        ev_id = int(getattr(ev, "id", 0))
        if other not in out or ev_id > out[other][0]:
            out[other] = (ev_id, [str(k) for k in payload.get("matched_on") or []])
    return {other: keys for other, (_id, keys) in out.items()}
