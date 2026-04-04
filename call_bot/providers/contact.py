"""Contact DI provider — repository + protocol aliases."""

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
    ContactDispositionWriter,
    ContactFieldUpdater,
    ContactPhoneChecker,
)
from supabase import AsyncClient


class ContactProvider(Provider):
    """ContactRepository exposed as concrete + protocols at two scopes.

    REQUEST scope: full repo (batch reader, call marker, assignment, phone checker,
    writer, deleter).
    APP scope: ContactByIdReader + ContactCallMarker — stateless, safe to share.
    Used by webhook handler which runs outside request lifecycle.
    """

    @provide(scope=Scope.REQUEST)
    def contact_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[
        ContactRepository,
        ContactBatchReader,
        ContactCallMarker,
        ContactAssignmentFetcher,
        ContactAssignmentReleaser,
        ContactPhoneChecker,
        ContactBulkWriter,
        ContactBulkDeleter,
        ContactDispositionWriter,
        ContactFieldUpdater,
    ]:
        """Create ContactRepository at REQUEST scope for full CRUD."""
        return ContactRepository(client)

    @provide(scope=Scope.APP)
    def contact_reader_app(
        self,
        client: AsyncClient,
    ) -> AnyOf[ContactByIdReader, ContactCallMarker]:
        """APP-scope for webhook (stateless, wraps APP-scope client)."""
        return ContactRepository(client)
