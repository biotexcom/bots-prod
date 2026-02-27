"""Contact DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.contact_repo import ContactRepository
from call_bot.services.protocols import ContactReader, ContactWriter
from supabase import AsyncClient


class ContactProvider(Provider):
    """REQUEST scope: ContactRepository exposed as three types."""

    scope = Scope.REQUEST

    @provide
    def contact_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[ContactRepository, ContactReader, ContactWriter]:
        """Create ContactRepository, exposed as all three types."""
        return ContactRepository(client)
