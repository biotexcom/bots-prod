"""DI provider for TabRenderCoordinator (Phase S5c)."""

from __future__ import annotations

from aiogram import Bot
from dishka import Provider, Scope, provide

from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import CardDataFetcher, QATabHandler
from apps.call_bot.services.tab_render_coordinator import TabRenderCoordinator
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import ListPageFetcher
from libs.core.config import Settings
from libs.repositories.protocols import ObzvonGateReader


class TabRenderCoordinatorProvider(Provider):
    """REQUEST scope: TabRenderCoordinator with deps (Facade — see S5c plan)."""

    @provide(scope=Scope.REQUEST)
    def coordinator(  # noqa: PLR0913
        self,
        card_fetcher: CardDataFetcher,
        list_fetcher: ListPageFetcher,
        main_msg: MainMessageService,
        session: RedisTraineeSession,
        pot_session: RedisPotentialSession,
        call_state: RedisCallState,
        settings: Settings,
        gate: ObzvonGateReader,
        bot: Bot,
        qa: QATabHandler,
    ) -> TabRenderCoordinator:
        return TabRenderCoordinator(
            card_fetcher=card_fetcher,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            session=session,
            pot_session=pot_session,
            call_state=call_state,
            settings=settings,
            gate=gate,
            bot=bot,
            qa=qa,
        )
