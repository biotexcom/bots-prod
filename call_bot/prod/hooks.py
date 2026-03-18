"""Production lifecycle hooks — always run."""

import contextlib

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from call_bot.features.topic.provide_menu import provide_menu
from libs.bot_info import setup_bot_info
from libs.config import Settings
from libs.lifecycle import LifecycleHook

logger = structlog.get_logger(__name__)


class BotInfoHook(LifecycleHook):
    """Set bot name, description, and commands at startup."""

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        await setup_bot_info(bot)


class MenuMessageHook(LifecycleHook):
    """Send topic menu at startup, delete on shutdown."""

    __slots__ = ("_msg_id",)

    def __init__(self) -> None:
        self._msg_id: int | None = None

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        self._msg_id = await provide_menu(bot)

    async def on_shutdown(self, bot: Bot, settings: Settings) -> None:
        if self._msg_id is None or settings.call.topic_group_id is None:
            return
        with contextlib.suppress(TelegramAPIError):
            await bot.delete_message(settings.call.topic_group_id, self._msg_id)
        logger.info("menu_message_deleted", msg_id=self._msg_id)
