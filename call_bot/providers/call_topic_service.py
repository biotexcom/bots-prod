"""CallTopicServiceProvider — REQUEST-scoped CallTopicEnsurer."""

from aiogram import Bot
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.call_topic_service import CallTopicService
from libs.telegram.protocols import CallTopicEnsurer


class CallTopicServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self,
        bot: Bot,
        trainee_session: RedisTraineeSession,
    ) -> AnyOf[CallTopicService, CallTopicEnsurer]:
        return CallTopicService(bot=bot, trainee_session=trainee_session)
