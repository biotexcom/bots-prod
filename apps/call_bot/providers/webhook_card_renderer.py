"""DI provider for WebhookCardRenderer."""

from aiogram import Bot
from dishka import Provider, Scope, provide

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import CardDataFetcher
from apps.call_bot.services.webhook_card_renderer import WebhookCardRenderer
from libs.core.config import Settings


class WebhookCardRendererProvider(Provider):
    """REQUEST scope: WebhookCardRenderer(card_fetcher, bot, session, settings)."""

    @provide(scope=Scope.REQUEST)
    def webhook_card_renderer(
        self,
        card_fetcher: CardDataFetcher,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        settings: Settings,
        main_msg: MainMessageService,
    ) -> WebhookCardRenderer:
        return WebhookCardRenderer(
            card_fetcher, bot, trainee_session, settings, main_msg
        )
