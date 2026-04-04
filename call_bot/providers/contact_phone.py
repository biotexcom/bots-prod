"""Contact phone DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from call_bot.repositories.protocols import (
    ContactPhoneBulkWriter,
    ContactPhoneChecker,
    ContactPhoneReader,
    ContactPhoneWriter,
)
from supabase import AsyncClient


class ContactPhoneProvider(Provider):
    """ContactPhoneRepository at REQUEST scope."""

    @provide(scope=Scope.REQUEST)
    def phone_repo(
        self, client: AsyncClient
    ) -> AnyOf[
        ContactPhoneRepository,
        ContactPhoneReader,
        ContactPhoneWriter,
        ContactPhoneChecker,
        ContactPhoneBulkWriter,
    ]:
        return ContactPhoneRepository(client)
