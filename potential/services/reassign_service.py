"""Reassign contact to another manager."""

from __future__ import annotations

import json

import asyncpg
import structlog

from call_bot.repositories.manager_repo import ManagerRepository

logger = structlog.get_logger(__name__)


class ReassignService:
    __slots__ = ("_pool", "_manager_repo")

    def __init__(
        self,
        pool: asyncpg.Pool,
        manager_repo: ManagerRepository,
    ) -> None:
        self._pool = pool
        self._manager_repo = manager_repo

    async def reassign(
        self,
        *,
        contact_id: int,
        from_manager_id: int,
        to_manager_id: int,
    ) -> str:
        manager = await self._manager_repo.get_by_telegram_id(
            to_manager_id,
        )
        name = manager.pseudonym if manager else "?"

        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE call_bot.contacts"
                " SET assigned_to = $1"
                " WHERE id = $2",
                to_manager_id,
                contact_id,
            )
            payload = json.dumps({
                "to_manager_id": to_manager_id,
                "to_manager_name": name,
            })
            await conn.execute(
                "INSERT INTO call_bot.candidate_events"
                " (contact_id, event_type, payload, created_by)"
                " VALUES ($1, 'contact_reassigned',"
                " $2::jsonb, $3)",
                contact_id,
                payload,
                from_manager_id,
            )

        logger.info(
            "contact_reassigned",
            contact_id=contact_id,
            from_tid=from_manager_id,
            to_tid=to_manager_id,
            to_name=name,
        )
        return name
