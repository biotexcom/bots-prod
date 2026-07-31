"""DI provider for TakeReplaceService."""

from aiogram import Bot
from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from apps.call_bot.repositories.protocols import ContactBatchReader
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.take_replace_service import TakeReplaceService
from libs.core.config import Settings


class TakeReplaceProvider(Provider):
    """REQUEST scope: the silent hand-over of a taken card."""

    @provide(scope=Scope.REQUEST)
    def take_replace(
        self,
        session: RedisTraineeSession,
        redis: Redis,
        batch: ContactBatchReader,
        call_state: RedisCallState,
        bot: Bot,
        settings: Settings,
    ) -> TakeReplaceService:
        return TakeReplaceService(
            session=session,
            redis=redis,
            batch=batch,
            call_state=call_state,
            bot=bot,
            settings=settings,
        )
