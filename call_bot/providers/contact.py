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
    """REQUEST scope: ContactRepository exposed as concrete + protocols."""

    scope = Scope.REQUEST

    @provide
    def contact_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[
        ContactRepository,
        ContactBatchReader,
        ContactPhoneChecker,
        ContactByIdReader,
        ContactBulkWriter,
        ContactBulkDeleter,
    ]:
        """Create ContactRepository, exposed as all protocol types."""
        return ContactRepository(client)
