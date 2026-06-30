"""ArchiveServiceProvider — REQUEST scope, vends ContactArchiver Protocol (S6.8).

Phase S6 Phase 8: `ArchiveService.archive_contact` requires
`EventWriterOnConn.append_on_conn` on the events repo AND both
`mark_archived_on_conn` + `move_to_trash_on_conn` helpers on the contact repo
(bundled in `ContactArchiveWriter`). The service takes the concrete
`CandidateEventsRepository` directly because narrow single-method Protocols
are over-engineering for one consumer that already needs the full conn-aware
surface — same trade-off as `FinaleService`.
"""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.archive_service import ArchiveService
from apps.potential.services.protocols import ContactArchiver
from libs.repositories.protocols import ContactArchiveWriter


class ArchiveServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def archive_service(
        self,
        pool: asyncpg.Pool,
        events: CandidateEventsRepository,
        contacts: ContactArchiveWriter,
    ) -> AnyOf[ArchiveService, ContactArchiver]:
        return ArchiveService(
            pool=pool,
            events=events,
            contacts=contacts,
        )
