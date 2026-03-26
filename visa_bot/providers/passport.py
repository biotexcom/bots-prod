"""Passport DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from supabase import AsyncClient
from visa_bot.repositories.passport_repo import PassportRepository
from visa_bot.repositories.protocols import (
    PassportByNumberReader,
    PassportCurrentReader,
    PassportListReader,
    PassportWriter,
)


class PassportProvider(Provider):
    """PassportRepository exposed as concrete + protocols."""

    @provide(scope=Scope.REQUEST)
    def passport_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[
        PassportRepository,
        PassportCurrentReader,
        PassportListReader,
        PassportWriter,
        PassportByNumberReader,
    ]:
        return PassportRepository(client)
