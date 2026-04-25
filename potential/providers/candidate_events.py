"""CandidateEventsProvider — REQUEST-scoped repo + ISP protocols."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.repositories.protocols import (
    EventBulkReader,
    EventBulkWriter,
    EventReader,
    EventWriter,
    EventWriterOnConn,
)


class CandidateEventsProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(
        self,
        pool: asyncpg.Pool,
    ) -> AnyOf[
        CandidateEventsRepository,
        EventReader,
        EventWriter,
        EventWriterOnConn,
        EventBulkReader,
        EventBulkWriter,
    ]:
        return CandidateEventsRepository(pool)
