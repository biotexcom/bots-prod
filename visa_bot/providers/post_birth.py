"""PostBirth DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from supabase import AsyncClient
from visa_bot.repositories.post_birth_repo import PostBirthRepository
from visa_bot.repositories.protocols import PostBirthReader, PostBirthWriter


class PostBirthProvider(Provider):
    """PostBirthRepository exposed as concrete + protocols."""

    @provide(scope=Scope.REQUEST)
    def post_birth_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[PostBirthRepository, PostBirthReader, PostBirthWriter]:
        return PostBirthRepository(client)
