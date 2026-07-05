"""DI provider for MainMessageService."""

from aiogram import Bot
from dishka import Provider, Scope, provide

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from libs.repositories.unseen_lab_messages import UnseenLabCounts


class MainMessageServiceProvider(Provider):
    """REQUEST scope: MainMessageService(session, bot, unseen_reader)."""

    @provide(scope=Scope.REQUEST)
    def main_message_service(
        self,
        session: RedisTraineeSession,
        bot: Bot,
        unseen_reader: UnseenLabCounts,
    ) -> MainMessageService:
        # 1d C7: the 💎 tab 💬 badge source (UnseenProvider, libs manual list).
        return MainMessageService(session, bot, unseen_reader=unseen_reader)
