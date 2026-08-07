"""`RoomFeed` against real Postgres (plan T22, mig conduit/012)."""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from libs.rooms.feed import FeedRow, RoomFeed
from libs.rooms.models import AuthorKind, FeedKind, OwnerKind
from libs.rooms.repo import RoomsRepository
from tests.libs.rooms.conftest import wipe_rooms

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_UZ_GROUP = -1_004_500_000_001
_RU_GROUP = -1_004_500_000_002


@pytest_asyncio.fixture(loop_scope="session")
async def rooms(test_pool: asyncpg.Pool) -> tuple[int, int]:
    await wipe_rooms(test_pool)
    repo = RoomsRepository(test_pool)
    uz = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=1, language="uz", group_id=_UZ_GROUP
    )
    ru = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=1, language="ru", group_id=_RU_GROUP
    )
    return uz, ru


@pytest_asyncio.fixture(loop_scope="session")
async def feed(test_pool: asyncpg.Pool) -> RoomFeed:
    return RoomFeed(test_pool)


def _line(room_id: int, message_id: int, *, text: str, lang: str = "uz") -> FeedRow:
    return FeedRow(
        room_id=room_id,
        place="girl_topic",
        message_id=message_id,
        author_id=8542208463,
        author_kind=AuthorKind.HUMAN,
        lang=lang,
        text=text,
        speaker_role="lab_operator",
    )


async def test_append_returns_an_id_and_reads_back(
    feed: RoomFeed, rooms: tuple[int, int]
) -> None:
    uz, _ru = rooms
    feed_id = await feed.append(_line(uz, 100, text="tahlil tayyor"))
    assert feed_id > 0

    row = await feed.by_message(uz, 100)
    assert row is not None
    assert row.id == feed_id
    assert row.text == "tahlil tayyor"
    assert row.author_kind is AuthorKind.HUMAN
    assert row.kind is FeedKind.MESSAGE
    assert row.created_at is not None


async def test_twin_lookup_resolves_both_directions(
    feed: RoomFeed, rooms: tuple[int, int]
) -> None:
    uz, ru = rooms
    origin = await feed.append(_line(uz, 200, text="tahlil tayyor"))
    mirror = FeedRow(
        room_id=ru,
        place="girl_topic",
        message_id=900,
        author_id=8542208463,
        author_kind=AuthorKind.BOT_MIRROR,
        lang="ru",
        text="анализ готов",
        mirror_of=origin,
    )
    mirror_id = await feed.append(mirror)

    # origin → mirror
    twin = await feed.twin_of(uz, 200)
    assert twin is not None and twin.id == mirror_id and twin.message_id == 900
    # mirror → origin
    back = await feed.twin_of(ru, 900)
    assert back is not None and back.id == origin


async def test_a_line_with_no_twin_resolves_to_none(
    feed: RoomFeed, rooms: tuple[int, int]
) -> None:
    uz, _ru = rooms
    await feed.append(_line(uz, 210, text="alone"))
    assert await feed.twin_of(uz, 210) is None


async def test_twin_lookup_survives_edits_on_either_side(
    feed: RoomFeed, rooms: tuple[int, int]
) -> None:
    """Post-work regression (lab-acceptance-queue): an `edit` row shares the
    original's (room_id, message_id), so a twin lookup that anchors on the
    NEWEST row blindly resolves through the edit row — whose `mirror_of` is not
    the twin's join target — and every edited message silently loses its twin
    for all later edits, reactions and quote anchors. The lookup must anchor on
    the newest NON-edit row instead, in both directions and at any edit depth."""
    uz, ru = rooms
    origin_id = await feed.append(_line(uz, 220, text="tahlil tayyor"))
    mirror_id = await feed.append(
        FeedRow(
            room_id=ru,
            place="girl_topic",
            message_id=920,
            author_id=8542208463,
            author_kind=AuthorKind.BOT_MIRROR,
            lang="ru",
            text="анализ готов",
            mirror_of=origin_id,
        )
    )

    # First AND second edit on the ORIGIN side — the broken lookup died here.
    original = await feed.by_message(uz, 220)
    assert original is not None
    await feed.append_edit(original, "tahlil tayyor — 14:00")
    twin = await feed.twin_of(uz, 220)
    assert twin is not None and twin.id == mirror_id
    edited = await feed.by_message(uz, 220)
    assert edited is not None
    await feed.append_edit(edited, "tahlil tayyor — 15:00")
    twin = await feed.twin_of(uz, 220)
    assert twin is not None and twin.id == mirror_id

    # An edit on the MIRRORED side must not break the reverse lookup either.
    mirrored = await feed.by_message(ru, 920)
    assert mirrored is not None
    await feed.append_edit(mirrored, "анализ готов — 15:00")
    back = await feed.twin_of(ru, 920)
    assert back is not None and back.id == origin_id


async def test_an_edit_row_preserves_the_previous_version(
    feed: RoomFeed, rooms: tuple[int, int]
) -> None:
    uz, _ru = rooms
    first_id = await feed.append(_line(uz, 300, text="tahlil tayyor"))
    original = await feed.by_message(uz, 300)
    assert original is not None

    edit_id = await feed.append_edit(original, "tahlil tayyor emas")

    rows = {r.id: r for r in await feed.rows_for_room(uz)}
    assert rows[first_id].text == "tahlil tayyor"  # UNTOUCHED
    assert rows[edit_id].text == "tahlil tayyor emas"
    assert rows[edit_id].revises == first_id
    assert rows[edit_id].kind is FeedKind.EDIT


async def test_mark_deleted_stamps_and_never_erases(
    feed: RoomFeed, rooms: tuple[int, int]
) -> None:
    uz, _ru = rooms
    await feed.append(_line(uz, 400, text="ushbu satr o'chiriladi"))

    marked = await feed.mark_deleted(uz, 400)
    assert marked is not None
    assert marked.deleted_at is not None
    assert marked.text == "ushbu satr o'chiriladi"  # the words survive


async def test_marking_a_line_the_feed_never_saw_answers_none(
    feed: RoomFeed, rooms: tuple[int, int]
) -> None:
    # This is how the observer tells our line from a service plaque.
    uz, _ru = rooms
    assert await feed.mark_deleted(uz, 999_999) is None


async def test_reconstruction_rebuilds_both_rooms(
    feed: RoomFeed, rooms: tuple[int, int]
) -> None:
    uz, ru = rooms
    pairs = []
    for index in range(3):
        origin = await feed.append(_line(uz, 500 + index, text=f"uz line {index}"))
        mirror = await feed.append(
            FeedRow(
                room_id=ru,
                place="girl_topic",
                message_id=700 + index,
                author_id=8542208463,
                author_kind=AuthorKind.BOT_MIRROR,
                lang="ru",
                text=f"ru line {index}",
                mirror_of=origin,
            )
        )
        pairs.append((origin, mirror))

    uz_rows = await feed.rows_for_room(uz)
    ru_rows = await feed.rows_for_room(ru)
    assert [r.text for r in uz_rows] == ["uz line 0", "uz line 1", "uz line 2"]
    assert [r.text for r in ru_rows] == ["ru line 0", "ru line 1", "ru line 2"]
    for origin, mirror in pairs:
        found = await feed.twin_of(
            uz, next(r.message_id for r in uz_rows if r.id == origin)
        )
        assert found is not None and found.id == mirror


async def test_rows_for_room_pages_by_keyset(
    feed: RoomFeed, rooms: tuple[int, int]
) -> None:
    uz, _ru = rooms
    ids = [await feed.append(_line(uz, 600 + i, text=f"line {i}")) for i in range(5)]
    first_two = await feed.rows_for_room(uz, limit=2)
    assert [r.id for r in first_two] == ids[:2]
    rest = await feed.rows_for_room(uz, after_id=ids[1])
    assert [r.id for r in rest] == ids[2:]


async def test_a_file_row_links_to_files_not_a_copy(
    feed: RoomFeed, rooms: tuple[int, int], test_pool: asyncpg.Pool
) -> None:
    uz, _ru = rooms
    file_row_id: int = await test_pool.fetchval(
        """
        INSERT INTO call_bot.files
            (contact_id, category, telegram_file_id, content_hash, source)
        VALUES (NULL, 'analysis', 'AgACAgIAAx0', 'deadbeef', 'lab')
        RETURNING id
        """
    )
    feed_id = await feed.append(
        FeedRow(
            room_id=uz,
            place="girl_topic",
            message_id=800,
            author_id=8542208463,
            author_kind=AuthorKind.HUMAN,
            lang="uz",
            file_row_id=file_row_id,
            telegram_file_id="AgACAgIAAx0",
        )
    )
    row = await feed.by_message(uz, 800)
    assert row is not None and row.id == feed_id
    assert row.file_row_id == file_row_id
    assert row.text is None  # no bytes, no copy — a reference


async def test_the_table_stores_no_bytes() -> None:
    from pathlib import Path

    sql = Path("db/migrations/conduit/012_room_messages.sql").read_text()
    assert "bytea" not in sql.lower()
