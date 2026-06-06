"""Tests for InfraProvider — APP scope DI provider."""

import os

from aiogram import Bot
from dishka import make_async_container
from redis.asyncio import Redis

from libs.config import Settings
from libs.providers.infra import InfraProvider


def test_settings_has_optional_telegram_webhook_ip_defaulting_empty() -> None:
    s = Settings(_env_file=os.environ.get("ENV_FILE", ".env.test"))  # type: ignore[call-arg]
    assert s.telegram_webhook_ip == ""


class TestInfraProvider:
    async def test_provides_settings(self) -> None:
        container = make_async_container(InfraProvider())
        settings = await container.get(Settings)

        assert isinstance(settings, Settings)
        assert settings.bot_token  # non-empty
        await container.close()

    async def test_settings_is_singleton(self) -> None:
        container = make_async_container(InfraProvider())
        s1 = await container.get(Settings)
        s2 = await container.get(Settings)

        assert s1 is s2
        await container.close()

    async def test_provides_bot(self) -> None:
        container = make_async_container(InfraProvider())
        bot = await container.get(Bot)

        assert isinstance(bot, Bot)
        await container.close()

    async def test_provides_redis_client(self) -> None:
        container = make_async_container(InfraProvider())
        redis = await container.get(Redis)

        assert isinstance(redis, Redis)
        await container.close()

    async def test_bot_disables_link_preview_globally(self) -> None:
        container = make_async_container(InfraProvider())
        bot = await container.get(Bot)

        assert bot.default.link_preview_is_disabled is True
        await container.close()
