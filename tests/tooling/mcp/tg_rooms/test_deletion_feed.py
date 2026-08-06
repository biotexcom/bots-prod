"""T37: the observer's feed, against real Postgres.

What is proven here is the SQL, because that is where the promise lives: a
deletion stamps a time and leaves every word in place, and the twin lookup finds
the copy from either end of the pair.
"""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from libs.rooms.feed import FeedRow, RoomFeed
from libs.rooms.models import AuthorKind
from libs.rooms.repo import RoomsRepository
from tooling.mcp.tg_rooms.daemon.deletion_feed import PostgresDeletionFeed
from tooling.mcp.tg_rooms.daemon.observer import TwinRef

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_UZ_GROUP = -1_004_700_000_001
_RU_GROUP = -1_004_700_000_002


@pytest_asyncio.fixture(loop_scope="session")
async def rooms(test_pool: asyncpg.Pool) -> tuple[int, int]:
    await test_pool.execute("DELETE FROM call_bot.room_send_surfaces")
    await test_pool.execute("DELETE FROM call_bot.room_messages")
    await test_pool.execute("DELETE FROM call_bot.rooms")
    repo = RoomsRepository(test_pool)
    from libs.rooms.models import OwnerKind

    uz = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=1, language="uz", group_id=_UZ_GROUP
    )
    ru = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=1, language="ru", group_id=_RU_GROUP
    )
    return uz, ru


def _line(
    room_id: int,
    message_id: int,
    *,
    author_kind: AuthorKind = AuthorKind.HUMAN,
    mirror_of: int | None = None,
) -> FeedRow:
    return FeedRow(
        room_id=room_id,
        place="general",
        message_id=message_id,
        author_id=777,
        author_kind=author_kind,
        lang="uz",
        text="Assalomu alaykum",
        mirror_of=mirror_of,
    )


async def test_a_chat_we_own_resolves_to_its_room(
    test_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    uz, _ru = rooms
    feed = PostgresDeletionFeed(test_pool)

    assert await feed.room_id_for_group(_UZ_GROUP) == uz
    assert await feed.room_id_for_group(-1_004_999_999_999) is None


async def test_the_original_row_is_never_erased(
    test_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    """A deleted line stays readable in the record — which is the whole reason
    the record exists."""
    uz, _ru = rooms
    await RoomFeed(test_pool).append(_line(uz, 900))
    feed = PostgresDeletionFeed(test_pool)

    assert await feed.mark_deleted(uz, 900) is True

    row = await test_pool.fetchrow(
        "SELECT text, deleted_at FROM call_bot.room_messages "
        "WHERE room_id = $1 AND message_id = $2",
        uz,
        900,
    )
    assert row is not None
    assert row["text"] == "Assalomu alaykum"
    assert row["deleted_at"] is not None


async def test_a_deletion_of_an_unknown_message_is_ignored(
    test_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    uz, _ru = rooms

    assert await PostgresDeletionFeed(test_pool).mark_deleted(uz, 4242) is False


async def test_the_twin_is_found_from_either_end_of_the_pair(
    test_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    uz, ru = rooms
    room_feed = RoomFeed(test_pool)
    origin_id = await room_feed.append(_line(uz, 900))
    await room_feed.append(
        _line(ru, 500, author_kind=AuthorKind.BOT_MIRROR, mirror_of=origin_id)
    )
    feed = PostgresDeletionFeed(test_pool)

    # the human deletes the ORIGIN → the mirrored copy is the twin
    assert await feed.twin_ref(uz, 900) == TwinRef(group_id=_RU_GROUP, message_id=500)
    # and the other way round, for a deletion in the mirrored room
    assert await feed.twin_ref(ru, 500) == TwinRef(group_id=_UZ_GROUP, message_id=900)


async def test_a_line_with_no_twin_has_no_twin_ref(
    test_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    uz, _ru = rooms
    await RoomFeed(test_pool).append(_line(uz, 900))

    assert await PostgresDeletionFeed(test_pool).twin_ref(uz, 900) is None
