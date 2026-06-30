"""Manager repository — data access for call_bot.managers via asyncpg."""

from __future__ import annotations

import asyncpg
import structlog

from libs.ad_intake.pool_flags import POOL_FLAG_SOURCES
from libs.models.enums import ManagerRole
from libs.models.manager import Manager

logger = structlog.get_logger(__name__)


class ManagerRepository:
    """asyncpg wrapper for call_bot.managers table."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def get_by_telegram_id(self, telegram_id: int) -> Manager | None:
        row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.managers WHERE telegram_id = $1",
            telegram_id,
        )
        if row is None:
            return None
        logger.debug("manager_fetched", telegram_id=telegram_id)
        return Manager.model_validate(dict(row))

    async def get_active_by_role(self, role: ManagerRole) -> list[Manager]:
        rows = await self._pool.fetch(
            "SELECT * FROM call_bot.managers WHERE role = $1 AND is_active = true",
            role.value,
        )
        logger.debug("active_managers_fetched", role=role.value, count=len(rows))
        return [Manager.model_validate(dict(r)) for r in rows]

    async def get_all(self) -> list[Manager]:
        rows = await self._pool.fetch(
            "SELECT * FROM call_bot.managers ORDER BY is_active DESC, id",
        )
        logger.debug("all_managers_fetched", count=len(rows))
        return [Manager.model_validate(dict(r)) for r in rows]

    async def get_by_id(self, manager_id: int) -> Manager | None:
        row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.managers WHERE id = $1",
            manager_id,
        )
        if row is None:
            return None
        logger.debug("manager_by_id_fetched", manager_id=manager_id)
        return Manager.model_validate(dict(row))

    async def get_ad_pool_sources(self, telegram_id: int) -> frozenset[str]:
        # Column names come from the constant POOL_FLAG_SOURCES registry
        # (whitelist, never user input) — database.md dynamic-SQL rule.
        cols = ", ".join(sorted(POOL_FLAG_SOURCES))
        row = await self._pool.fetchrow(
            f"SELECT {cols} FROM call_bot.managers"
            " WHERE telegram_id = $1 AND is_active",
            telegram_id,
        )
        if row is None:
            return frozenset()
        sources = frozenset().union(
            *(POOL_FLAG_SOURCES[col] for col in POOL_FLAG_SOURCES if row[col])
        )
        logger.debug(
            "ad_pool_sources_fetched", telegram_id=telegram_id, sources=sorted(sources)
        )
        return sources
