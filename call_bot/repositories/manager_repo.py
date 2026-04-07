"""Manager repository — data access for call_bot.managers via asyncpg."""

from __future__ import annotations

from typing import Any

import asyncpg
import structlog

from libs.models.enums import ManagerRole
from libs.models.manager import Manager

logger = structlog.get_logger(__name__)


class ManagerRepository:
    """asyncpg wrapper for call_bot.managers table."""

    __slots__ = ("_pool",)

    _ALLOWED_COLUMNS: frozenset[str] = frozenset({
        "telegram_id", "pseudonym", "real_name", "email", "email_password",
        "spreadsheet_id", "unitalk_login", "unitalk_password", "sip_line",
        "role", "is_active",
    })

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
            "SELECT * FROM call_bot.managers WHERE id = $1", manager_id,
        )
        if row is None:
            return None
        logger.debug("manager_by_id_fetched", manager_id=manager_id)
        return Manager.model_validate(dict(row))

    async def update_active(self, manager_id: int, *, is_active: bool) -> Manager:
        row = await self._pool.fetchrow(
            "UPDATE call_bot.managers SET is_active = $1 WHERE id = $2 RETURNING *",
            is_active, manager_id,
        )
        if row is None:
            msg = f"Manager {manager_id} not found"
            raise ValueError(msg)
        logger.debug(
            "manager_active_updated",
            manager_id=manager_id, is_active=is_active,
        )
        return Manager.model_validate(dict(row))

    async def upsert(self, row: dict[str, Any]) -> None:
        bad = row.keys() - self._ALLOWED_COLUMNS
        if bad:
            logger.error("forbidden_columns_rejected", bad=bad)
            msg = f"Forbidden columns: {bad}"
            raise ValueError(msg)
        cols = list(row.keys())
        vals = list(row.values())
        placeholders = ", ".join(f"${i + 1}" for i in range(len(cols)))
        col_names = ", ".join(cols)
        update_set = ", ".join(
            f"{c} = EXCLUDED.{c}" for c in cols if c != "telegram_id"
        )
        await self._pool.execute(
            f"INSERT INTO call_bot.managers ({col_names}) VALUES ({placeholders}) "
            f"ON CONFLICT (telegram_id) DO UPDATE SET {update_set}",
            *vals,
        )
        logger.debug("manager_upserted", telegram_id=row.get("telegram_id"))

    async def update_spreadsheet_id(self, manager_id: int, spreadsheet_id: str) -> None:
        await self._pool.execute(
            "UPDATE call_bot.managers SET spreadsheet_id = $1 WHERE id = $2",
            spreadsheet_id, manager_id,
        )
        logger.info("manager_spreadsheet_updated", manager_id=manager_id)

    async def delete_by_telegram_ids(self, telegram_ids: list[int]) -> None:
        if not telegram_ids:
            return
        await self._pool.execute(
            "DELETE FROM call_bot.managers WHERE telegram_id = ANY($1::bigint[])",
            telegram_ids,
        )
        logger.debug("managers_deleted", count=len(telegram_ids))
