"""Tests for UnitalkProvider — DI wiring."""

from dishka import Provider, Scope, make_async_container, provide

from call_bot.providers.unitalk import UnitalkProvider
from call_bot.services.protocols import CallInitiator
from call_bot.services.unitalk_service import UnitalkService
from libs.config import Settings


class _TestInfra(Provider):
    scope = Scope.APP

    @provide
    def settings(self) -> Settings:
        return Settings(
            _env_file=None,
            bot_token="test",
            supabase_url="https://test.supabase.co",
            supabase_key="test-key",
            database_url="postgresql://localhost/test",
            debug=True,
        )  # type: ignore[call-arg]


async def test_provides_unitalk_service() -> None:
    """UnitalkProvider registers UnitalkService as CallInitiator."""
    container = make_async_container(_TestInfra(), UnitalkProvider())
    async with container() as request:
        service = await request.get(CallInitiator)
        assert isinstance(service, UnitalkService)

    await container.close()


async def test_provides_unitalk_service_directly() -> None:
    """Can also resolve as UnitalkService directly."""
    container = make_async_container(_TestInfra(), UnitalkProvider())
    async with container() as request:
        service = await request.get(UnitalkService)
        assert isinstance(service, UnitalkService)

    await container.close()
