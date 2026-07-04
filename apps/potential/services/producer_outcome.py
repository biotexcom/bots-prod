"""ProducerOutcomeService — the C7 DB-outcome seatbelt of the ✅ turn.

Bundles the three snapshot reads (newest event id · program · newest passport
id) and the outcome verdict in ONE place, so the confirm handler stays inside
handlers.md §2's DI budget and every outcome arm is unit-testable. The DB
outcome is the TRUTH — ToolSignals and the brain's reply text never are."""

from __future__ import annotations

from dataclasses import dataclass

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
        """The four arms, cheapest-first: a new SENT_TO_LAB / link event, a
        changed program, a new passport row."""
        evs = await self._events.get_for_contact(contact_id)
        sent = any(
            e.id > snap.max_event_id and e.event_type == EventType.SENT_TO_LAB
            for e in evs
        )
        linked = any(
            e.id > snap.max_event_id
            and e.event_type == EventType.CONTACT_LINK_SUSPECTED
            for e in evs
        )
        if sent or linked:
            return ConfirmOutcome(ok=True, sent=sent)
        if await self._program.get_program_type(contact_id) != snap.program_before:
            return ConfirmOutcome(ok=True, sent=False)
        ok = await self._passports.max_id_for_contact(contact_id) > snap.max_passport_id
        return ConfirmOutcome(ok=ok, sent=False)
