"""Development lifecycle hooks — only imported when settings.debug is True."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

from call_bot.lifecycle import LifecycleHook
from call_bot.ngrok_tunnel import start_tunnel, stop_tunnel

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.fsm.storage.redis import RedisStorage
    from dishka import AsyncContainer

    from call_bot.config import Settings
    from call_bot.services.dev_load import DevLoadService, ManagerSeed

logger = structlog.get_logger(__name__)


class DevRedisHook(LifecycleHook):
    """Flush Redis on startup and shutdown for clean dev sessions."""

    __slots__ = ("_storage",)

    def __init__(self, storage: RedisStorage) -> None:
        self._storage = storage

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        await self._storage.redis.flushdb()
        logger.info("redis_flushed", phase="startup")

    async def on_shutdown(self, bot: Bot, settings: Settings) -> None:
        await self._storage.redis.flushdb()
        logger.info("redis_flushed", phase="shutdown")


class DevSeedHook(LifecycleHook):
    """Seed dev managers on startup, clean up on shutdown."""

    __slots__ = ("_container", "_seeds", "_service")

    def __init__(self, container: AsyncContainer, seeds: list[ManagerSeed]) -> None:
        self._container = container
        self._seeds = seeds
        self._service: DevLoadService | None = None

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        from call_bot.services.dev_load import DevLoadService

        self._service = await self._container.get(DevLoadService)
        await self._service.seed_managers(self._seeds)

    async def on_shutdown(self, bot: Bot, settings: Settings) -> None:
        if self._service:
            await self._service.cleanup()


class NgrokHook(LifecycleHook):
    """Start/stop ngrok tunnel for dev webhook exposure."""

    __slots__ = ("_auth_token", "_domain", "_port")

    def __init__(self, *, port: int, auth_token: str, domain: str | None) -> None:
        self._port = port
        self._auth_token = auth_token
        self._domain = domain

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        start_tunnel(port=self._port, auth_token=self._auth_token, domain=self._domain)

    async def on_shutdown(self, bot: Bot, settings: Settings) -> None:
        stop_tunnel()
