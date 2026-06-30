"""Contact phone DI provider — repository + protocol aliases."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from apps.call_bot.repositories.protocols import (
    ContactArchiveHistoryReader,
    ContactPhoneChecker,
    ContactPhoneReader,
    ContactPhoneWriter,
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
        ContactPhoneChecker,
        ContactArchiveHistoryReader,
    ]:
        return ContactPhoneRepository(pool)
