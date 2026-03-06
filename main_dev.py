"""Development entry point — seeds, ngrok, Redis flush, menu cleanup."""

import asyncio

import structlog
from aiogram.fsm.storage.base import DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from aiogram_dialog import setup_dialogs
from dishka.integrations.aiogram import setup_dishka

import call_bot.app as call_app
from call_bot.app.dev import DevState, dev_on_shutdown, dev_on_startup
from call_bot.config import get_settings
from call_bot.logging_config import setup_logging
from call_bot.services.protocols import WebhookResultWriter
from call_bot.webhook.server import create_webhook_app, run_webhook_server

logger = structlog.get_logger(__name__)


async def main() -> None:
    """Initialize and start the bot (development)."""
    settings = get_settings()
    setup_logging(json_logs=False)
    logger.info("bot_starting", mode="dev")

    storage = RedisStorage.from_url(
        settings.redis_url,
        key_builder=DefaultKeyBuilder(with_destiny=True),
    )
    bot = call_app.create_bot(settings)
    dp = call_app.create_dispatcher(storage)
    container = call_app.create_container()
    setup_dishka(container=container, router=dp, auto_inject=True)
    bg_factory = setup_dialogs(dp)

    # Composition root — OK per DI rules
    result_store = await container.get(WebhookResultWriter)
    webhook_app = create_webhook_app(
        webhook_secret=settings.unitalk_webhook_secret,
        bot=bot,
        bg_factory=bg_factory,
        result_store=result_store,
    )
    webhook_runner = await run_webhook_server(webhook_app, port=settings.webhook_port)
    logger.info("webhook_server_started", port=settings.webhook_port)

    dev_state: DevState | None = None
    menu_msg_id: int | None = None

    async def _startup() -> None:
        nonlocal dev_state, menu_msg_id
        dev_state = await dev_on_startup(bot, container, storage, settings)
        menu_msg_id = await call_app.on_startup(bot)

    async def _shutdown() -> None:
        if dev_state:
            await dev_on_shutdown(bot, dev_state, storage, settings, menu_msg_id)
        await call_app.on_shutdown(container, storage)

    dp.startup.register(_startup)
    dp.shutdown.register(_shutdown)

    try:
        await dp.start_polling(bot)
    finally:
        await webhook_runner.cleanup()
        logger.info("bot_stopped")


if __name__ == "__main__":
    asyncio.run(main())
