"""`call_bot.room_send_surfaces` — where one send lives in each room (mig lab/012).

Before the two-rooms concept a send had one card and one topic, and their ids sat
on `lab_sends`. A lab now holds a PAIR of rooms, so a send has a card and a topic
in EACH, and the ids live here — one row per (send, room), which is exactly what
makes `ensure_send_surface` idempotent under retry.
"""

from __future__ import annotations

from dataclasses import dataclass

import asyncpg


@dataclass(frozen=True, slots=True)
class SendSurface:
    """Where one send's card and topic live inside ONE room."""

    send_id: int
    room_id: int
    thread_id: int | None
    board_message_id: int | None
    header_message_id: int | None


class LabRoomsRepository:
    """The per-room surface ids of a lab send."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def surfaces_for(self, send_id: int) -> list[SendSurface]:
        """Every room this send has surfaces in, in a stable order."""
        rows = await self._pool.fetch(
            """
            SELECT send_id, room_id, thread_id, board_message_id, header_message_id
            FROM call_bot.room_send_surfaces
            WHERE send_id = $1
            ORDER BY room_id
            """,
            send_id,
        )
        return [SendSurface(**dict(row)) for row in rows]

    async def surface_in(self, send_id: int, room_id: int) -> SendSurface | None:
        """One send's surfaces in one room, or None before it has any."""
        row = await self._pool.fetchrow(
            """
            SELECT send_id, room_id, thread_id, board_message_id, header_message_id
            FROM call_bot.room_send_surfaces
            WHERE send_id = $1 AND room_id = $2
            """,
            send_id,
            room_id,
        )
        return SendSurface(**dict(row)) if row is not None else None

    async def upsert_surface(
        self,
        send_id: int,
        room_id: int,
        *,
        thread_id: int | None = None,
        board_message_id: int | None = None,
        header_message_id: int | None = None,
    ) -> None:
        """Record what exists so far. A second call UPDATES, never inserts.

        Each id is written only when it is KNOWN: passing None leaves whatever is
        already stored, so `ensure_send_surface` can post the card, save it, then
        open the topic and save that, and a crash between the two steps loses
        nothing.
        """
        await self._pool.execute(
            """
            INSERT INTO call_bot.room_send_surfaces
                (send_id, room_id, thread_id, board_message_id, header_message_id)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (send_id, room_id) DO UPDATE SET
                thread_id = COALESCE(EXCLUDED.thread_id,
                                     room_send_surfaces.thread_id),
                board_message_id = COALESCE(EXCLUDED.board_message_id,
                                            room_send_surfaces.board_message_id),
                header_message_id = COALESCE(EXCLUDED.header_message_id,
                                             room_send_surfaces.header_message_id)
            """,
            send_id,
            room_id,
            thread_id,
            board_message_id,
            header_message_id,
        )

    async def transfer_surfaces(self, old_send_id: int, new_send_id: int) -> int:
        """Hand every surface to a new send, in ONE transaction (C7).

        A reschedule reuses the card and the topic but writes a NEW `lab_sends`
        row. Both sends pointing at one message id — even briefly — is what makes
        a repaint hit the wrong card, so the move is atomic and the old send is
        left owning nothing.
        """
        async with self._pool.acquire() as conn, conn.transaction():
            moved: int = await conn.fetchval(
                """
                WITH moved AS (
                    UPDATE call_bot.room_send_surfaces
                    SET send_id = $2
                    WHERE send_id = $1
                    RETURNING 1
                )
                SELECT count(*) FROM moved
                """,
                old_send_id,
                new_send_id,
            )
        return moved

    async def send_id_for_thread(self, room_id: int, thread_id: int) -> int | None:
        """Which send a girl's topic belongs to, for an update arriving in it."""
        send_id: int | None = await self._pool.fetchval(
            """
            SELECT send_id FROM call_bot.room_send_surfaces
            WHERE room_id = $1 AND thread_id = $2
            """,
            room_id,
            thread_id,
        )
        return send_id


class NoRoomSurfaces:
    """The pre-rooms stand-in: no persisted surfaces, and writes go nowhere.

    A service handed this posts one surface per room the registry knows and
    records nothing — exactly what every test written before T30 asserts, and
    what keeps a light unit test from having to build a database.
    """

    __slots__ = ()

    async def surfaces_for(self, send_id: int) -> list[SendSurface]:
        """No room has a recorded surface."""
        return []

    async def upsert_surface(
        self, send_id: int, room_id: int, **ids: int | None
    ) -> None:
        """Nothing to record."""
