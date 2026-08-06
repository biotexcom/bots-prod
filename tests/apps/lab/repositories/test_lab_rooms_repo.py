"""`LabRoomsRepository` against real Postgres (plan T23, mig lab/012)."""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository
from libs.rooms.models import OwnerKind
from libs.rooms.repo import RoomsRepository

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_UZ_GROUP = -1_004_600_000_001
_RU_GROUP = -1_004_600_000_002


@pytest_asyncio.fixture(loop_scope="session")
async def rooms(db_pool: asyncpg.Pool) -> tuple[int, int]:
    await db_pool.execute("DELETE FROM call_bot.room_send_surfaces")
    await db_pool.execute("DELETE FROM call_bot.room_messages")
    await db_pool.execute("DELETE FROM call_bot.rooms")
    repo = RoomsRepository(db_pool)
    uz = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=1, language="uz", group_id=_UZ_GROUP
    )
    ru = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=1, language="ru", group_id=_RU_GROUP
    )
    return uz, ru


@pytest_asyncio.fixture(loop_scope="session")
async def repo(db_pool: asyncpg.Pool) -> LabRoomsRepository:
    return LabRoomsRepository(db_pool)


async def _make_send(pool: asyncpg.Pool) -> int:
    send_id: int = await pool.fetchval(
        """
        INSERT INTO call_bot.lab_sends (lab_id, program, passport_file_id)
        VALUES (1, 'surrogacy', 'AgACpassport')
        RETURNING id
        """
    )
    return send_id


async def test_surface_rows_are_unique_per_send_and_room(
    repo: LabRoomsRepository, db_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    uz, _ru = rooms
    send_id = await _make_send(db_pool)

    await repo.upsert_surface(send_id, uz, board_message_id=100)
    await repo.upsert_surface(send_id, uz, thread_id=55)

    surfaces = await repo.surfaces_for(send_id)
    assert len(surfaces) == 1  # a second upsert UPDATES, never inserts
    assert surfaces[0].board_message_id == 100  # the earlier id survived
    assert surfaces[0].thread_id == 55


async def test_a_partial_upsert_never_erases_what_is_already_known(
    repo: LabRoomsRepository, db_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    # ensure_send_surface saves the card, then opens the topic; a crash between
    # the two must not lose the card.
    uz, _ru = rooms
    send_id = await _make_send(db_pool)
    await repo.upsert_surface(
        send_id, uz, board_message_id=100, thread_id=55, header_message_id=101
    )
    await repo.upsert_surface(send_id, uz)  # nothing new known

    surface = await repo.surface_in(send_id, uz)
    assert surface is not None
    assert (surface.board_message_id, surface.thread_id, surface.header_message_id) == (
        100,
        55,
        101,
    )


async def test_each_room_keeps_its_own_surfaces(
    repo: LabRoomsRepository, db_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    uz, ru = rooms
    send_id = await _make_send(db_pool)
    await repo.upsert_surface(send_id, uz, board_message_id=100, thread_id=55)
    await repo.upsert_surface(send_id, ru, board_message_id=200, thread_id=66)

    surfaces = {s.room_id: s for s in await repo.surfaces_for(send_id)}
    assert surfaces[uz].board_message_id == 100
    assert surfaces[ru].board_message_id == 200
    assert surfaces[uz].thread_id != surfaces[ru].thread_id


async def test_transfer_moves_every_row_to_the_new_send(
    repo: LabRoomsRepository, db_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    uz, ru = rooms
    old = await _make_send(db_pool)
    new = await _make_send(db_pool)
    await repo.upsert_surface(old, uz, board_message_id=100, thread_id=55)
    await repo.upsert_surface(old, ru, board_message_id=200, thread_id=66)

    moved = await repo.transfer_surfaces(old, new)

    assert moved == 2
    assert await repo.surfaces_for(old) == []  # the old send owns nothing
    carried = {s.room_id: s for s in await repo.surfaces_for(new)}
    assert carried[uz].board_message_id == 100  # ids preserved, not re-created
    assert carried[uz].thread_id == 55
    assert carried[ru].board_message_id == 200
    assert carried[ru].thread_id == 66


async def test_transfer_of_a_send_with_no_surfaces_is_a_no_op(
    repo: LabRoomsRepository, db_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    old = await _make_send(db_pool)
    new = await _make_send(db_pool)
    assert await repo.transfer_surfaces(old, new) == 0


async def test_cascade_delete_with_the_send(
    repo: LabRoomsRepository, db_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    uz, _ru = rooms
    send_id = await _make_send(db_pool)
    await repo.upsert_surface(send_id, uz, board_message_id=100)

    await db_pool.execute("DELETE FROM call_bot.lab_sends WHERE id = $1", send_id)

    assert await repo.surfaces_for(send_id) == []


async def test_a_thread_resolves_back_to_its_send(
    repo: LabRoomsRepository, db_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    uz, ru = rooms
    send_id = await _make_send(db_pool)
    await repo.upsert_surface(send_id, uz, thread_id=55)

    assert await repo.send_id_for_thread(uz, 55) == send_id
    # The same thread number in the OTHER room is a different topic entirely.
    assert await repo.send_id_for_thread(ru, 55) is None


async def test_a_room_cannot_be_deleted_while_a_send_still_lives_in_it(
    repo: LabRoomsRepository, db_pool: asyncpg.Pool, rooms: tuple[int, int]
) -> None:
    # The FK is what stops a bootstrap re-run from orphaning live surfaces.
    uz, _ru = rooms
    send_id = await _make_send(db_pool)
    await repo.upsert_surface(send_id, uz, board_message_id=100)

    with pytest.raises(asyncpg.ForeignKeyViolationError):
        await db_pool.execute("DELETE FROM call_bot.rooms WHERE id = $1", uz)
