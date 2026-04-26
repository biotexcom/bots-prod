"""ContactPotentialProvider — REQUEST-scoped reader over call_bot.contacts."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from potential.repositories.contact_potential_repo import ContactPotentialRepository
from potential.repositories.protocols import (
    ContactActiveIdsReader,
    ContactPotentialReader,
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
    ]:
        return ContactPotentialRepository(pool)
