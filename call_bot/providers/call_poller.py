"""CallPoller DI provider — APP scope."""

from aiogram import Bot
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactByIdReader
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.call_poller import CallPollerService
from call_bot.services.protocols import CallHistoryReader, CallPollerEnsurer
from libs.config import Settings


class CallPollerProvider(Provider):
    """APP scope: CallPollerService for background polling."""

    @provide(scope=Scope.APP)
    def call_poller(
        self,
        history: CallHistoryReader,
        call_state: RedisCallState,
        reader: ContactByIdReader,
        session: RedisTraineeSession,
        settings: Settings,
        bot: Bot,
    ) -> AnyOf[CallPollerService, CallPollerEnsurer]:
        return CallPollerService(
            history=history,
            call_state=call_state,
            reader=reader,
            session=session,
            settings=settings,
            bot=bot,
        )
