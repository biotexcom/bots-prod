"""`call_bot.room_messages` — the append-only record of both rooms (mig conduit/012).

Append-only is a promise with teeth: `append` is the only INSERT, an edit writes
a NEW row that `revises` the old one, and `mark_deleted` is the single permitted
UPDATE — it stamps a time and leaves every word in place.

Nothing here talks to Telegram. The feed is written BEFORE the twin is posted, so
a failed post leaves a recoverable row rather than a lost line (norms §4).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime

import asyncpg

from libs.rooms.models import AuthorKind, FeedKind, RoomPlace

_FIELDS = (
    "id",
    "room_id",
    "place",
    "contact_id",
    "send_id",
    "thread_id",
    "message_id",
    "author_id",
    "author_kind",
    "speaker_role",
    "lang",
    "text",
    "file_row_id",
    "telegram_file_id",
    "reply_to_message_id",
    "mirror_of",
    "kind",
    "revises",
    "deleted_at",
    "created_at",
)

_COLUMNS = ", ".join(_FIELDS)
# The twin query joins the table to a CTE, so every column needs its table —
# an unqualified `id` there is ambiguous and Postgres refuses the whole query.
_M_COLUMNS = ", ".join("m." + name for name in _FIELDS)


@dataclass(frozen=True, slots=True)
class FeedRow:
    """One line of a room's history. `id` is 0 until the row is appended."""

    room_id: int
    place: RoomPlace
    message_id: int
    author_id: int
    author_kind: AuthorKind
    lang: str
    kind: FeedKind = FeedKind.MESSAGE
    contact_id: int | None = None
    send_id: int | None = None
    thread_id: int | None = None
    speaker_role: str | None = None
    text: str | None = None
    file_row_id: int | None = None
    telegram_file_id: str | None = None
    reply_to_message_id: int | None = None
    mirror_of: int | None = None
    revises: int | None = None
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    id: int = 0


def _row(record: asyncpg.Record) -> FeedRow:
    data = dict(record)
    return FeedRow(
        **{
            **data,
            "author_kind": AuthorKind(data["author_kind"]),
            "kind": FeedKind(data["kind"]),
        }
    )


class RoomFeed:
    """Reads and appends room history. One table, no caching."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def append(self, row: FeedRow) -> int:
        """Record one line and return its feed id."""
        feed_id: int = await self._pool.fetchval(
            """
            INSERT INTO call_bot.room_messages (
                room_id, place, contact_id, send_id, thread_id, message_id,
                author_id, author_kind, speaker_role, lang, text, file_row_id,
                telegram_file_id, reply_to_message_id, mirror_of, kind, revises
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14,
                    $15, $16, $17)
            RETURNING id
            """,
            row.room_id,
            row.place,
            row.contact_id,
            row.send_id,
            row.thread_id,
            row.message_id,
            row.author_id,
            str(row.author_kind),
            row.speaker_role,
            row.lang,
            row.text,
            row.file_row_id,
            row.telegram_file_id,
            row.reply_to_message_id,
            row.mirror_of,
            str(row.kind),
            row.revises,
        )
        return feed_id

    async def by_message(self, room_id: int, message_id: int) -> FeedRow | None:
        """The feed row a chat message belongs to, or None if we never saw it."""
        record = await self._pool.fetchrow(
            f"""
            SELECT {_COLUMNS} FROM call_bot.room_messages
            WHERE room_id = $1 AND message_id = $2
            ORDER BY id DESC LIMIT 1
            """,
            room_id,
            message_id,
        )
        return _row(record) if record is not None else None

    async def twin_of(self, room_id: int, message_id: int) -> FeedRow | None:
        """The copy of this line in the OTHER room — both directions.

        A mirrored line points at its origin through `mirror_of`; the origin has
        no such pointer, so the lookup has to try both ways. One query does it.

        The anchor row is the newest NON-edit row of the pair: an `edit` row
        shares the original's `(room_id, message_id)` but carries neither the
        twin's `mirror_of` target nor its own — resolving through it (the old
        `ORDER BY id DESC` alone) meant every edited message lost its twin for
        all later edits, reactions and quote anchors (post-work review,
        lab-acceptance-queue).
        """
        record = await self._pool.fetchrow(
            f"""
            WITH origin AS (
                SELECT id, mirror_of FROM call_bot.room_messages
                WHERE room_id = $1 AND message_id = $2 AND kind <> 'edit'
                ORDER BY id DESC LIMIT 1
            )
            SELECT {_M_COLUMNS} FROM call_bot.room_messages m, origin
            WHERE m.id = origin.mirror_of OR m.mirror_of = origin.id
            ORDER BY m.id LIMIT 1
            """,
            room_id,
            message_id,
        )
        return _row(record) if record is not None else None

    async def mark_deleted(self, room_id: int, message_id: int) -> FeedRow | None:
        """Stamp the deletion. The text is NEVER touched.

        Returns the row as it now stands, or None when the feed never held it —
        which is how the observer tells «somebody deleted our line» from
        «somebody deleted a service plaque».
        """
        record = await self._pool.fetchrow(
            f"""
            UPDATE call_bot.room_messages SET deleted_at = now()
            WHERE id = (
                SELECT id FROM call_bot.room_messages
                WHERE room_id = $1 AND message_id = $2
                ORDER BY id DESC LIMIT 1
            )
            RETURNING {_COLUMNS}
            """,
            room_id,
            message_id,
        )
        return _row(record) if record is not None else None

    async def rows_for_room(
        self, room_id: int, *, after_id: int = 0, limit: int = 500
    ) -> list[FeedRow]:
        """One room's lines in order — keyset paged, never OFFSET."""
        records = await self._pool.fetch(
            f"""
            SELECT {_COLUMNS} FROM call_bot.room_messages
            WHERE room_id = $1 AND id > $2
            ORDER BY id
            LIMIT $3
            """,
            room_id,
            after_id,
            limit,
        )
        return [_row(r) for r in records]

    async def append_edit(self, previous: FeedRow, new_text: str) -> int:
        """Record a rewording as a NEW row; the previous one stays untouched."""
        return await self.append(
            replace(
                previous,
                id=0,
                text=new_text,
                kind=FeedKind.EDIT,
                revises=previous.id,
                created_at=None,
                deleted_at=None,
            )
        )
