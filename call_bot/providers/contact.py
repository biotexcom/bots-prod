"""Contact DI provider — repository + protocol aliases."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.contact_repo import ContactRepository
from call_bot.repositories.protocols import (
    ContactAssignmentFetcher,
    ContactAssignmentReleaser,
    ContactBatchReader,
    ContactBulkDeleter,
    ContactBulkWriter,
    ContactByIdReader,
    ContactCallMarker,
    ContactCreator,
    ContactDispositionWriter,
    ContactFieldUpdater,
)


class ContactProvider(Provider):
    """ContactRepository exposed as concrete + protocols at two scopes."""

    @provide(scope=Scope.REQUEST)
    def contact_repo(
        self,
        pool: asyncpg.Pool,
    ) -> AnyOf[
        ContactRepository,
        ContactBatchReader,
        ContactCallMarker,
        ContactAssignmentFetcher,
        ContactAssignmentReleaser,
        ContactBulkWriter,
        ContactBulkDeleter,
        ContactCreator,
        ContactDispositionWriter,
        ContactFieldUpdater,
    ]:
        return ContactRepository(pool)

    @provide(scope=Scope.APP)
    def contact_reader_app(
        self,
        pool: asyncpg.Pool,
    ) -> AnyOf[ContactByIdReader, ContactCallMarker]:
        return ContactRepository(pool)
