"""Unitalk DI provider — httpx client + UnitalkService."""

from collections.abc import AsyncIterable

import httpx
from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.services.protocols import CallHistoryReader, CallInitiator
from apps.call_bot.services.unitalk_service import UnitalkService
from libs.core.config import Settings


class UnitalkProvider(Provider):
    """APP scope: httpx.AsyncClient and UnitalkService."""

    @provide(scope=Scope.APP)
    async def httpx_client(self) -> AsyncIterable[httpx.AsyncClient]:
        """Long-lived httpx client with connection pooling."""
        async with httpx.AsyncClient() as client:
            yield client

    @provide(scope=Scope.APP)
    def unitalk_service(
        self,
        client: httpx.AsyncClient,
        settings: Settings,
    ) -> AnyOf[UnitalkService, CallInitiator, CallHistoryReader]:
        """UnitalkService exposed as both concrete and protocol type."""
        return UnitalkService(
            client=client,
            api_url=settings.call.unitalk_api_url,
            api_token=settings.call.unitalk_api_token,
        )
