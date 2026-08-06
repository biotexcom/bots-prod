"""`call_bot.rooms` — the registry of every room the bot speaks in (mig 027)."""

from __future__ import annotations

import asyncpg

from libs.rooms.models import OwnerKind, RoomLanguage, RoomRow

_COLUMNS = "id, owner_kind, owner_id, language, group_id, invite_link, is_active"


class RoomsRepository:
    """Reads and writes rooms. No caching: the registry is read at startup."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def active_for(
        self, owner_kind: OwnerKind, owner_id: int | None = None
    ) -> list[RoomRow]:
        """Every live room of one owner, in a stable language order."""
        rows = await self._pool.fetch(
            f"""
            SELECT {_COLUMNS}
            FROM call_bot.rooms
            WHERE owner_kind = $1
              AND ($2::bigint IS NULL OR owner_id = $2)
              AND is_active
            ORDER BY owner_id, language
            """,
            str(owner_kind),
            owner_id,
        )
        return [RoomRow(**dict(row)) for row in rows]

    async def by_group_id(self, group_id: int) -> RoomRow | None:
        """Which room an update came from, or None for a chat we do not own."""
        row = await self._pool.fetchrow(
            f"SELECT {_COLUMNS} FROM call_bot.rooms WHERE group_id = $1",
            group_id,
        )
        return RoomRow(**dict(row)) if row is not None else None

    async def create(
        self,
        *,
        owner_kind: OwnerKind,
        owner_id: int | None,
        language: RoomLanguage,
        group_id: int,
    ) -> int:
        """Record a freshly created room and return its id."""
        room_id: int = await self._pool.fetchval(
            """
            INSERT INTO call_bot.rooms (owner_kind, owner_id, language, group_id)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            str(owner_kind),
            owner_id,
            language,
            group_id,
        )
        return room_id

    async def set_invite_link(self, room_id: int, link: str) -> None:
        """Store the join-request link the bot created for this room."""
        await self._pool.execute(
            "UPDATE call_bot.rooms SET invite_link = $2 WHERE id = $1",
            room_id,
            link,
        )
