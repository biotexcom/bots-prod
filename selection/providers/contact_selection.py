"""ContactSelectionProvider — REQUEST-scoped reader over call_bot.contacts."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from selection.repositories.contact_selection_repo import ContactSelectionRepository
from selection.repositories.protocols import ContactSelectionReader


class ContactSelectionProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(
        self,
        pool: asyncpg.Pool,
    ) -> AnyOf[ContactSelectionRepository, ContactSelectionReader]:
        return ContactSelectionRepository(pool)
