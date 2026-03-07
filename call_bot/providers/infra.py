"""Infrastructure DI provider — APP scope resources."""

from collections.abc import AsyncIterable

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dishka import Provider, Scope, provide

from call_bot.config import Settings, get_settings
from supabase import AsyncClient, acreate_client


class InfraProvider(Provider):
    """APP scope: Settings, Supabase AsyncClient, Bot."""

    @provide(scope=Scope.APP)
    def get_settings(self) -> Settings:
        """Return cached settings singleton."""
        return get_settings()

    @provide(scope=Scope.APP)
    async def get_supabase(self, settings: Settings) -> AsyncIterable[AsyncClient]:
        """Create Supabase async client, yield it for the app lifetime."""
        client = await acreate_client(settings.supabase_url, settings.supabase_key)
        yield client
        await client.postgrest.aclose()

    @provide(scope=Scope.APP)
    def bot(self, settings: Settings) -> Bot:
        """Telegram bot instance with HTML parse mode."""
        return Bot(
            token=settings.bot_token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
