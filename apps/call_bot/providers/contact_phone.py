"""Contact phone DI provider — repository + protocol aliases."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from apps.call_bot.repositories.protocols import (
    ContactArchiveHistoryReader,
    ContactPhoneReader,
    ContactPhoneWriter,
    LiveCardByDigitsReader,
    PhoneConflictGateway,
    PhoneGuardGateway,
    PhoneHistoryReader,
)


class ContactPhoneProvider(Provider):
    """ContactPhoneRepository at REQUEST scope."""

    @provide(scope=Scope.REQUEST)
    def phone_repo(
        self,
        pool: asyncpg.Pool,
    ) -> AnyOf[
        ContactPhoneRepository,
        ContactPhoneReader,
        ContactPhoneWriter,
        ContactArchiveHistoryReader,
        LiveCardByDigitsReader,
        PhoneConflictGateway,
        PhoneGuardGateway,
        PhoneHistoryReader,
    ]:
        return ContactPhoneRepository(pool)
