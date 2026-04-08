"""Infrastructure DI provider — APP scope shared resources."""

from collections.abc import AsyncIterable

import asyncpg
import structlog
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from libs.config import Settings, get_settings
from supabase import AsyncClient, acreate_client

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
    """APP scope: Settings, asyncpg Pool, Supabase AsyncClient, Bot, Redis."""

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
    async def get_supabase(self, settings: Settings) -> AsyncIterable[AsyncClient]:
        """Create Supabase async client, yield it for the app lifetime."""
        client = await acreate_client(settings.supabase_url, settings.supabase_key)
        yield client
        await client.postgrest.aclose()

    @provide(scope=Scope.APP)
    def bot(self, settings: Settings) -> Bot:
        """Telegram bot instance with HTML parse mode."""
        return Bot(
            token=settings.bot_token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )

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
        await client.ping()
        logger.info("redis_client_created")
        yield client
        await client.aclose()
        logger.info("redis_client_closed")
