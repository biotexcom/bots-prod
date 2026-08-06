"""The observer's `DeletionFeed`, over the real tables (T37).

The daemon runs OUTSIDE the bot process and holds its own connection (`TG_ROOMS_DSN`),
so it reads `call_bot.rooms` and `call_bot.room_messages` directly rather than
through the bot's repositories — importing `libs.rooms` here would drag the whole
aiogram/dishka graph into a process that has no use for it.

Three questions, three queries, all keyed on what the observer actually knows:
a channel and a message id.
"""

from __future__ import annotations

import asyncpg

from tooling.mcp.tg_rooms.daemon.observer import TwinRef


class PostgresDeletionFeed:
    """Answers the observer's three questions from the room feed."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def room_id_for_group(self, group_id: int) -> int | None:
        """Which room a chat is, or None for a chat we do not own."""
        room_id: int | None = await self._pool.fetchval(
            "SELECT id FROM call_bot.rooms WHERE group_id = $1", group_id
        )
        return room_id

    async def mark_deleted(self, room_id: int, message_id: int) -> bool:
        """Stamp the deletion; True when the feed actually held that line.

        The TEXT is never touched — a deleted line stays readable in the record,
        which is the whole reason the record exists."""
        stamped: int | None = await self._pool.fetchval(
            """
            UPDATE call_bot.room_messages SET deleted_at = now()
            WHERE id = (
                SELECT id FROM call_bot.room_messages
                WHERE room_id = $1 AND message_id = $2
                ORDER BY id DESC LIMIT 1
            )
            RETURNING id
            """,
            room_id,
            message_id,
        )
        return stamped is not None

    async def twin_ref(self, room_id: int, message_id: int) -> TwinRef | None:
        """Where the copy of this line lives, or None if it has none.

        Both directions, like `RoomFeed.twin_of`: a mirrored line points at its
        origin through `mirror_of` and the origin points at nothing, so the
        lookup has to try both ways. The room's `group_id` comes back with it —
        the deleter speaks Bot API chat ids, not room ids."""
        row = await self._pool.fetchrow(
            """
            WITH origin AS (
                SELECT id, mirror_of FROM call_bot.room_messages
                WHERE room_id = $1 AND message_id = $2
                ORDER BY id DESC LIMIT 1
            )
            SELECT r.group_id, m.message_id
            FROM call_bot.room_messages m
            JOIN call_bot.rooms r ON r.id = m.room_id, origin
            WHERE m.id = origin.mirror_of OR m.mirror_of = origin.id
            ORDER BY m.id LIMIT 1
            """,
            room_id,
            message_id,
        )
        if row is None:
            return None
        return TwinRef(group_id=int(row["group_id"]), message_id=int(row["message_id"]))
