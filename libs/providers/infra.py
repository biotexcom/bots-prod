"""Infrastructure DI provider — APP scope shared resources."""

from collections.abc import AsyncIterable

import asyncpg
import structlog
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ParseMode
from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from libs.core.config import Settings, get_settings
from libs.telegram.transient_retry import TelegramTransientRetryMiddleware

logger = structlog.get_logger(__name__)


async def _init_connection(conn: asyncpg.Connection) -> None:
    """Register JSON/JSONB codecs for each new connection."""
    import json

    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog"
    )
    await conn.set_type_codec(
        "json", encoder=json.dumps, decoder=json.loads, schema="pg_catalog"
    )


class InfraProvider(Provider):
    """APP scope: Settings, asyncpg Pool, Bot, Redis."""

    @provide(scope=Scope.APP)
    def get_settings(self) -> Settings:
        """Return cached settings singleton."""
        return get_settings()

    @provide(scope=Scope.APP)
    async def get_pool(self, settings: Settings) -> AsyncIterable[asyncpg.Pool]:
        """asyncpg connection pool for call_bot direct DB access."""
        try:
            pool = await asyncpg.create_pool(
                dsn=settings.database_url,
                min_size=2,
                max_size=10,
                command_timeout=60,
                init=_init_connection,
            )
        except Exception:
            logger.exception("asyncpg_pool_creation_failed")
            raise
        logger.info("asyncpg_pool_created", min_size=2, max_size=10)
        yield pool
        await pool.close()
        logger.info("asyncpg_pool_closed")

    @provide(scope=Scope.APP)
    def bot(self, settings: Settings) -> Bot:
        """Telegram bot — HTML parse mode + link previews disabled globally.

        link_preview_is_disabled=True removes the auto web-preview plashka that
        Telegram renders for the wa.me/t.me marker links on contact cards. The
        💬/📱 markers stay clickable; no business message relies on a preview.

        §11.8: a global session timeout strictly < the 60s FSM events_isolation
        lock TTL. Any hung Telegram call (send/edit/delete) now fails at ~28s — the
        handler unwinds and releases the lock while still owned → LockNotOwnedError
        cannot occur. Covers the card edit too (supersedes a per-call timeout). 28s
        is well above any legitimate call incl. the ~30 KB xlsx send_document.
        """
        base_url = settings.lab.bot_api_base_url
        if base_url:
            # LAB2b: route the whole bot through the self-hosted local Bot API
            # server. is_local=True → get_file returns an absolute on-disk path
            # (shared volume) and download reads from disk, lifting the 20 MB cap
            # so УЗИ videos can be pulled. Configuring the base URL does NOT open a
            # connection here (the session is lazy → boot-safe); the first real API
            # call in the lifespan (setup_bot_info) is what actually hits it.
            session = AiohttpSession(
                api=TelegramAPIServer.from_base(base_url, is_local=True),
                timeout=28,
            )
            logger.info("bot_local_api_server", base_url=base_url)
        else:
            session = AiohttpSession(timeout=28)
        logger.info("bot_session_timeout_set", timeout_s=28)
        bot = Bot(
            token=settings.bot_token,
            session=session,
            default=DefaultBotProperties(
                parse_mode=ParseMode.HTML,
                link_preview_is_disabled=True,
            ),
        )
        # fix-1 F2-38: transient-network retry under every idempotent call.
        bot.session.middleware(TelegramTransientRetryMiddleware())
        return bot

    @provide(scope=Scope.APP)
    async def redis(self, settings: Settings) -> AsyncIterable[Redis]:
        """Redis client for shared use (FSM storage, call state, sessions)."""
        client: Redis = Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            max_connections=20,
            socket_timeout=5,
            socket_connect_timeout=10,
            socket_keepalive=True,
            health_check_interval=30,
        )
        await client.ping()  # type: ignore[misc]
        logger.info("redis_client_created")
        yield client
        await client.aclose()
        logger.info("redis_client_closed")
