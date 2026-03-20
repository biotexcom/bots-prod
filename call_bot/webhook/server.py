"""Webhook aiohttp server — factory and runner."""

import structlog
from aiogram import Bot
from aiohttp import web

from call_bot.repositories.protocols import ContactByIdReader
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.webhook.unitalk import create_unitalk_routes
from libs.config import Settings

logger = structlog.get_logger(__name__)


def create_webhook_app(
    *,
    webhook_secret: str,
    call_state: RedisCallState,
    session: RedisTraineeSession,
    reader: ContactByIdReader,
    bot: Bot,
    settings: Settings,
) -> web.Application:
    """Create aiohttp app for webhook endpoints."""
    app = web.Application()
    app["webhook_secret"] = webhook_secret
    app["call_state"] = call_state
    app["session"] = session
    app["reader"] = reader
    app["bot"] = bot
    app["settings"] = settings
    create_unitalk_routes(app)
    app.router.add_get("/health", _health_handler)
    return app


async def _health_handler(_request: web.Request) -> web.Response:
    """Liveness probe for Docker healthcheck."""
    return web.Response(text="ok")


async def run_webhook_server(
    app: web.Application,
    *,
    host: str = "0.0.0.0",  # nosec B104
    port: int = 8080,
) -> web.AppRunner:
    """Start aiohttp server (non-blocking, for use with asyncio).

    Returns the AppRunner for graceful shutdown via ``await runner.cleanup()``.
    """
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host, port)
    logger.info("webhook_server_starting", host=host, port=port)
    await site.start()
    return runner
