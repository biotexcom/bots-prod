"""Dev lifecycle — seeds, ngrok, cleanup."""

import contextlib
from dataclasses import dataclass

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.redis import RedisStorage
from dishka import AsyncContainer

from call_bot.config import Settings
from call_bot.ngrok_tunnel import start_tunnel, stop_tunnel
from call_bot.services.dev_load import DevLoadService, ManagerSeed

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class DevState:
    """State shared between dev startup and shutdown."""

    bootstrap: DevLoadService | None
    seeds: list[ManagerSeed]


def _build_manager_seeds(settings: Settings) -> list[ManagerSeed]:
    """Build seed list from env variables. Empty if no IDs configured."""
    seeds: list[ManagerSeed] = []
    if settings.owner_telegram_id:
        seeds.append(
            ManagerSeed(
                telegram_id=settings.owner_telegram_id,
                name="Owner",
                role="owner",
            )
        )
    if settings.trainee_telegram_id:
        seeds.append(
            ManagerSeed(
                telegram_id=settings.trainee_telegram_id,
                name="Trainee",
                role="trainee",
            )
        )
    return seeds


async def dev_on_startup(
    bot: Bot,
    container: AsyncContainer,
    storage: RedisStorage,
    settings: Settings,
) -> DevState:
    """Dev startup: flush Redis, seed managers, start ngrok."""
    seeds = _build_manager_seeds(settings)
    bootstrap: DevLoadService | None = None

    if seeds:
        await storage.redis.flushdb()
        logger.info("redis_flushed", phase="startup")
        bootstrap = await container.get(DevLoadService)
        await bootstrap.seed_managers(seeds)

    if settings.ngrok_auth_token:
        start_tunnel(
            port=settings.webhook_port,
            auth_token=settings.ngrok_auth_token,
            domain=settings.ngrok_domain,
        )

    logger.info("dev_startup_complete")
    return DevState(bootstrap=bootstrap, seeds=seeds)


async def dev_on_shutdown(
    bot: Bot,
    state: DevState,
    storage: RedisStorage,
    settings: Settings,
    menu_msg_id: int | None,
) -> None:
    """Dev shutdown: stop ngrok, cleanup seeds, flush Redis, delete menu."""
    if settings.ngrok_auth_token:
        stop_tunnel()

    if state.bootstrap:
        await state.bootstrap.cleanup()
        await storage.redis.flushdb()
        logger.info("redis_flushed", phase="shutdown")

    if menu_msg_id and settings.owner_group_id:
        with contextlib.suppress(TelegramAPIError):
            await bot.delete_message(settings.owner_group_id, menu_msg_id)

    logger.info("dev_shutdown_complete")
