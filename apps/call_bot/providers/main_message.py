"""DI provider for MainMessageService."""

from aiogram import Bot
from dishka import Provider, Scope, provide

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService


class MainMessageServiceProvider(Provider):
    """REQUEST scope: MainMessageService(session, bot)."""

    @provide(scope=Scope.REQUEST)
    def main_message_service(
        self, session: RedisTraineeSession, bot: Bot
    ) -> MainMessageService:
        return MainMessageService(session, bot)
