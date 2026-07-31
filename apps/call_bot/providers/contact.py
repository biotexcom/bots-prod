"""Contact DI provider — repository + protocol aliases."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.repositories.contact_repo import ContactRepository
from apps.call_bot.repositories.protocols import (
    ContactAdopter,
    ContactArchiveWriter,
    ContactAssignmentFetcher,
    ContactAssignmentReleaser,
    ContactBatchReader,
    ContactByIdAnyReader,
    ContactByIdReader,
    ContactCallMarker,
    ContactCreator,
    ContactDispositionWriter,
    ContactFieldUpdater,
    ContactInProgramWriter,
    ContactPipelineMarker,
    ContactReturnToQueueWriter,
)


class ContactProvider(Provider):
    """ContactRepository exposed as concrete + protocols at two scopes."""

    @provide(scope=Scope.REQUEST)
    def contact_repo(
        self,
        pool: asyncpg.Pool,
    ) -> AnyOf[
        ContactRepository,
        ContactAdopter,
        ContactBatchReader,
        ContactCallMarker,
        ContactAssignmentFetcher,
        ContactAssignmentReleaser,
        ContactByIdAnyReader,
        ContactCreator,
        ContactDispositionWriter,
        ContactFieldUpdater,
        ContactInProgramWriter,
        ContactPipelineMarker,
        ContactReturnToQueueWriter,
        ContactArchiveWriter,
    ]:
        return ContactRepository(pool)

    @provide(scope=Scope.APP)
    def contact_reader_app(
        self,
        pool: asyncpg.Pool,
    ) -> AnyOf[ContactByIdReader, ContactCallMarker]:
        return ContactRepository(pool)
