"""ProducerOutcomeService — the C7 DB-outcome seatbelt of the ✅ turn.

Bundles the three snapshot reads (newest event id · program · newest passport
id) and the outcome verdict in ONE place, so the confirm handler stays inside
handlers.md §2's DI budget and every outcome arm is unit-testable. The truth is
a committed DB trace OR a code-set post-success delivery signal
(ToolSignals.deliver_committed, fix-4 §4.1) — the brain's reply text never is."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from apps.potential.models.enums import EventType
from apps.potential.repositories.passport_repo import PassportRepository
from apps.potential.repositories.protocols import EventReader, ProgramTypeWriter


@dataclass(frozen=True, slots=True)
class OutcomeSnapshot:
    """Taken BEFORE the CONFIRMED turn; compared against after it."""

    max_event_id: int
    program_before: str | None
    max_passport_id: int


@dataclass(frozen=True, slots=True)
class ConfirmOutcome:
    ok: bool  # ANY committed trace appeared — the ✅ turn did real work
    sent: bool  # specifically a SENT_TO_LAB event — drives the toast wording
    # The newest post-snapshot SENT_TO_LAB payload (№16b) — the adapter
    # cross-checks it against the confirm's [[FACTS:]] line. None when
    # `sent` is False.
    sent_payload: dict[str, Any] | None = None


class ProducerOutcomeService:
    __slots__ = ("_events", "_passports", "_program")

    def __init__(
        self,
        *,
        events: EventReader,
        program: ProgramTypeWriter,
        passports: PassportRepository,
    ) -> None:
        self._events = events
        self._program = program
        self._passports = passports

    async def take_snapshot(self, contact_id: int) -> OutcomeSnapshot:
        events = await self._events.get_for_contact(contact_id)
        return OutcomeSnapshot(
            max_event_id=max((e.id for e in events), default=0),
            program_before=await self._program.get_program_type(contact_id),
            max_passport_id=await self._passports.max_id_for_contact(contact_id),
        )

    async def outcome(self, contact_id: int, snap: OutcomeSnapshot) -> ConfirmOutcome:
        """The event arms, cheapest-first: a new SENT_TO_LAB / link /
        reasoned-close event, a delivered girl-bound lab question
        (LAB_MESSAGE direction=manager, fix-4 §4.1), a changed program, a new
        passport row. PARTNER_MESSAGES_SEEN and identity answers are
        deliberately NOT arms (C15 / fix-3) — they are not confirm-gated and
        would fake an outcome."""
        evs = await self._events.get_for_contact(contact_id)
        new_sends = [
            e
            for e in evs
            if e.id > snap.max_event_id and e.event_type == EventType.SENT_TO_LAB
        ]
        linked = any(
            e.id > snap.max_event_id
            and e.event_type
            in (
                EventType.CONTACT_LINK_SUSPECTED,
                # C15 (1d): close_send confirms. identity answers are NOT
                # confirm-gated (fix-3) — like PARTNER_MESSAGES_SEEN they must
                # not fake an outcome.
                EventType.ACTION_CANCELLED,
            )
            for e in evs
        )
        if new_sends or linked:
            newest = max(new_sends, key=lambda e: e.id) if new_sends else None
            return ConfirmOutcome(
                ok=True,
                sent=bool(new_sends),
                sent_payload=newest.payload if newest is not None else None,
            )
        delivered = any(
            e.id > snap.max_event_id
            and e.event_type == EventType.LAB_MESSAGE
            and e.payload.get("direction") == "manager"
            for e in evs
        )
        if delivered:
            # fix-4 §4.1: a delivered girl-bound lab question (written by
            # _run_deliver_to_topic ONLY) is a confirm outcome. Direction
            # filter is mandatory — lab-direction rows arrive concurrently
            # from the receive loop and are not confirm-gated.
            return ConfirmOutcome(ok=True, sent=False)
        if await self._program.get_program_type(contact_id) != snap.program_before:
            return ConfirmOutcome(ok=True, sent=False)
        ok = await self._passports.max_id_for_contact(contact_id) > snap.max_passport_id
        return ConfirmOutcome(ok=ok, sent=False)
