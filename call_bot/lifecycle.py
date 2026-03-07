"""Lifecycle hook infrastructure — startup/shutdown in deterministic order."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from aiogram import Bot

    from call_bot.config import Settings

logger = structlog.get_logger(__name__)


class LifecycleHook:
    """Base class for startup/shutdown hooks. Override what you need."""

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        """Called during bot startup. No-op by default."""

    async def on_shutdown(self, bot: Bot, settings: Settings) -> None:
        """Called during bot shutdown. No-op by default."""


class LifecycleManager:
    """Runs hooks in registration order (startup) / reversed order (shutdown)."""

    __slots__ = ("_hooks",)

    def __init__(self) -> None:
        self._hooks: list[LifecycleHook] = []

    def register(self, hook: LifecycleHook) -> None:
        self._hooks.append(hook)

    async def startup(self, bot: Bot, settings: Settings) -> None:
        for hook in self._hooks:
            logger.info("lifecycle_startup", hook=type(hook).__name__)
            await hook.on_startup(bot, settings)

    async def shutdown(self, bot: Bot, settings: Settings) -> None:
        for hook in reversed(self._hooks):
            try:
                logger.info("lifecycle_shutdown", hook=type(hook).__name__)
                await hook.on_shutdown(bot, settings)
            except Exception:
                logger.exception("lifecycle_shutdown_error", hook=type(hook).__name__)
