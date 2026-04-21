"""TopicServiceProvider — REQUEST-scoped PotentialTopicService + ISP protocols."""

from aiogram import Bot
from dishka import AnyOf, Provider, Scope, provide

from libs.telegram.protocols import (
    PotentialTopicEnsurer,
    PotentialTopicHider,
    PotentialTopicRefresher,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.topic_service import PotentialTopicService


class TopicServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self,
        bot: Bot,
        session: RedisPotentialSession,
    ) -> AnyOf[
        PotentialTopicService,
        PotentialTopicEnsurer,
        PotentialTopicHider,
        PotentialTopicRefresher,
    ]:
        return PotentialTopicService(bot=bot, session=session)
