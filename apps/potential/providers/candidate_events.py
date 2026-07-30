"""CandidateEventsProvider — REQUEST-scoped repo + ISP protocols.

The repo is provided as `MirrorEventWriter`: the SAME repository, with every
successful append firing the instant mirror (fix-3 §4.8). It is a subclass
rather than a delegating wrapper so the concrete `CandidateEventsRepository`
key keeps getting a real repository — one object, every protocol satisfied.
"""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.potential.adapters.mirror_writer import MirrorEventWriter
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.repositories.protocols import (
    EventBulkReader,
    EventBulkWriter,
    EventReader,
    EventWriter,
    EventWriterOnConn,
)
from apps.potential.services.mirror import MirrorService
from libs.repositories.protocols import PipelineEntryWriter


class CandidateEventsProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(
        self,
        pool: asyncpg.Pool,
        mirror: MirrorService,
    ) -> AnyOf[
        CandidateEventsRepository,
        EventReader,
        EventWriter,
        EventWriterOnConn,
        EventBulkReader,
        EventBulkWriter,
        PipelineEntryWriter,
    ]:
        return MirrorEventWriter(pool, mirror=mirror)
