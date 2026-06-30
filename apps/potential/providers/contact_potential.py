"""ContactPotentialProvider — REQUEST-scoped reader over call_bot.contacts."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.potential.repositories.contact_potential_repo import (
    ContactPotentialRepository,
)
from apps.potential.repositories.protocols import (
    ContactActiveIdsReader,
    ContactPotentialReader,
    ProgramTypeWriter,
)


class ContactPotentialProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(
        self,
        pool: asyncpg.Pool,
    ) -> AnyOf[
        ContactPotentialRepository,
        ContactPotentialReader,
        ContactActiveIdsReader,
        ProgramTypeWriter,
    ]:
        return ContactPotentialRepository(pool)
