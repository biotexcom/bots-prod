"""Contact DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.contact_repo import ContactRepository
from call_bot.repositories.protocols import (
    ContactBatchReader,
    ContactBulkDeleter,
    ContactBulkWriter,
    ContactByIdReader,
    ContactPhoneChecker,
)
from supabase import AsyncClient


class ContactProvider(Provider):
    """ContactRepository exposed as concrete + protocols at two scopes.

    REQUEST scope: full repo (batch reader, phone checker, writer, deleter).
    APP scope: ContactByIdReader — stateless, safe to share. Used by poller
    and webhook handler which run outside request lifecycle.
    """

    @provide(scope=Scope.REQUEST)
    def contact_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[
        ContactRepository,
        ContactBatchReader,
        ContactPhoneChecker,
        ContactBulkWriter,
        ContactBulkDeleter,
    ]:
        """Create ContactRepository at REQUEST scope for full CRUD."""
        return ContactRepository(client)

    @provide(scope=Scope.APP)
    def contact_reader_app(
        self,
        client: AsyncClient,
    ) -> ContactByIdReader:
        """APP-scope reader for poller/webhook (stateless, wraps APP-scope client)."""
        return ContactRepository(client)
