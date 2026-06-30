"""Reassign contact to another manager."""

from __future__ import annotations

import json

import asyncpg
import structlog

from apps.potential.errors import ReassignTargetMissingError, ReassignWriteError
from apps.potential.models.enums import EventType
from apps.potential.services.list_cache import ListRowCache
from libs.repositories.protocols import ManagerAuthChecker

logger = structlog.get_logger(__name__)


class ReassignService:
    __slots__ = ("_cache", "_manager_repo", "_pool")

    def __init__(
        self,
        pool: asyncpg.Pool,
        manager_repo: ManagerAuthChecker,
        cache: ListRowCache,
    ) -> None:
        self._pool = pool
        self._manager_repo = manager_repo
        self._cache = cache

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
        if manager is None:
            logger.warning(
                "reassign_target_not_found",
                to_manager_id=to_manager_id,
                contact_id=contact_id,
            )
            raise ReassignTargetMissingError(
                f"Target manager {to_manager_id} not found"
            )
        name = manager.pseudonym

        try:
            async with self._pool.acquire() as conn, conn.transaction():
                await conn.execute(
                    "UPDATE call_bot.contacts SET assigned_to = $1 WHERE id = $2",
                    to_manager_id,
                    contact_id,
                )
                payload = json.dumps(
                    {
                        "to_manager_id": to_manager_id,
                        "to_manager_name": name,
                    }
                )
                await conn.execute(
                    "INSERT INTO call_bot.candidate_events"
                    " (contact_id, event_type, payload, created_by)"
                    " VALUES ($1, $2, $3::jsonb, $4)",
                    contact_id,
                    EventType.CONTACT_REASSIGNED.value,
                    payload,
                    from_manager_id,
                )
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as e:
            raise ReassignWriteError("reassign transaction failed") from e

        # The contact left from_manager's list and joined to_manager's — both
        # cached row sets are now stale.
        self._cache.invalidate(from_manager_id)
        self._cache.invalidate(to_manager_id)

        logger.info(
            "contact_reassigned",
            contact_id=contact_id,
            from_tid=from_manager_id,
            to_tid=to_manager_id,
            to_name=name,
        )
        return name
