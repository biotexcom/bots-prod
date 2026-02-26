"""Tests for InfraProvider — APP scope DI provider."""

import pytest
from dishka import make_async_container

from call_bot.config import Settings
from call_bot.providers.infra_provider import InfraProvider
from supabase import AsyncClient


class TestInfraProvider:
    @pytest.mark.asyncio
    async def test_provides_settings(self) -> None:
        container = make_async_container(InfraProvider())
        settings = await container.get(Settings)

        assert isinstance(settings, Settings)
        assert settings.bot_token  # non-empty
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_supabase_client(self) -> None:
        container = make_async_container(InfraProvider())
        client = await container.get(AsyncClient)

        assert isinstance(client, AsyncClient)
        await container.close()

    @pytest.mark.asyncio
    async def test_settings_is_singleton(self) -> None:
        container = make_async_container(InfraProvider())
        s1 = await container.get(Settings)
        s2 = await container.get(Settings)

        assert s1 is s2
        await container.close()
