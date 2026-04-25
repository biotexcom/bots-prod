"""FinaleServiceProvider — REQUEST scope, vends ProgramJoinedMarker + NotJoinedMarker.

Phase S6 Phase 6: `FinaleService.mark_joined_program` requires BOTH
`EventReader.get_for_contact` (for the precondition re-check) AND
`EventWriterOnConn.append_on_conn` (for the transactional INSERT). Two narrow
Protocols are over-engineering for one consumer that legitimately needs both
methods, so we inject the concrete `CandidateEventsRepository` directly.
This is the documented exception per `.claude/rules/dependency-injection.md`
("Service-with-narrow-Protocols pattern" — narrow Protocols are preferred,
but a service that needs the full repo surface gets the concrete class).

Phase S6 Phase 7: `FinaleService.mark_not_joined_program` is a single-event
write (per `final-flow.md` Ветка B — `contacts.status` stays HOT/WARM, only
the `CONTACT_NOT_JOINED_PROGRAM` event is appended). It uses the same
underlying `CandidateEventsRepository` (via the `EventWriter.append`
method), so the same provider instance vends both Protocol slices.
"""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactInProgramWriter
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.finale_service import FinaleService
from potential.services.protocols import NotJoinedMarker, ProgramJoinedMarker


class FinaleServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def finale_service(
        self,
        pool: asyncpg.Pool,
        events: CandidateEventsRepository,
        contacts: ContactInProgramWriter,
    ) -> AnyOf[FinaleService, ProgramJoinedMarker, NotJoinedMarker]:
        return FinaleService(
            pool=pool,
            events=events,
            contacts=contacts,
        )
