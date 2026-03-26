"""Program DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from supabase import AsyncClient
from visa_bot.repositories.program_repo import ProgramRepository
from visa_bot.repositories.protocols import (
    ProgramListReader,
    ProgramReader,
    ProgramWriter,
)


class ProgramProvider(Provider):
    """ProgramRepository exposed as concrete + protocols."""

    @provide(scope=Scope.REQUEST)
    def program_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[ProgramRepository, ProgramReader, ProgramListReader, ProgramWriter]:
        return ProgramRepository(client)
