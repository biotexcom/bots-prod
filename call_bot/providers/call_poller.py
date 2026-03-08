"""CallPoller DI provider — APP scope."""

from aiogram import Bot
from dishka import AnyOf, Provider, Scope, provide

from call_bot.config import Settings
from call_bot.services.call_poller import CallPollerService
from call_bot.services.protocols import (
    CallHistoryReader,
    CallPollerEnsurer,
    CallResultPoller,
    WebhookResultWriter,
)


class CallPollerProvider(Provider):
    """APP scope: CallPollerService for background polling."""

    @provide(scope=Scope.APP)
    def call_poller(
        self,
        history: CallHistoryReader,
        store: WebhookResultWriter,
        settings: Settings,
        bot: Bot,
    ) -> AnyOf[CallPollerService, CallResultPoller, CallPollerEnsurer]:
        return CallPollerService(
            history=history,
            store=store,
            settings=settings,
            bot=bot,
        )
