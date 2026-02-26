"""Infrastructure DI provider — APP scope resources."""

from collections.abc import AsyncIterable

from dishka import Provider, Scope, provide

from call_bot.config import Settings, get_settings
from supabase import AsyncClient, acreate_client


class InfraProvider(Provider):
    """APP scope: Settings and Supabase AsyncClient."""

    @provide(scope=Scope.APP)
    def get_settings(self) -> Settings:
        """Return cached settings singleton."""
        return get_settings()

    @provide(scope=Scope.APP)
    async def get_supabase(self, settings: Settings) -> AsyncIterable[AsyncClient]:
        """Create Supabase async client, yield it for the app lifetime."""
        client = await acreate_client(settings.supabase_url, settings.supabase_key)
        yield client
