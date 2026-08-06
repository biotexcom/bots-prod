"""`RoomsRepository` against real Postgres (plan T21, mig call_bot/027)."""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from libs.rooms.models import OwnerKind
from libs.rooms.repo import RoomsRepository

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_UZ_GROUP = -1_004_405_154_202
_RU_GROUP = -1_004_405_154_203


@pytest_asyncio.fixture(loop_scope="session")
async def clean_rooms(test_pool: asyncpg.Pool) -> None:
    await test_pool.execute("DELETE FROM call_bot.rooms")


@pytest_asyncio.fixture(loop_scope="session")
async def repo(test_pool: asyncpg.Pool) -> RoomsRepository:
    return RoomsRepository(test_pool)


async def test_create_and_read_back_a_room_pair(
    repo: RoomsRepository, clean_rooms: None
) -> None:
    uz = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=7, language="uz", group_id=_UZ_GROUP
    )
    ru = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=7, language="ru", group_id=_RU_GROUP
    )
    assert uz != ru

    rooms = await repo.active_for(OwnerKind.LAB, 7)
    assert [r.language for r in rooms] == ["ru", "uz"]  # stable order, not insertion
    assert {r.group_id for r in rooms} == {_UZ_GROUP, _RU_GROUP}
    assert all(r.owner_kind == "lab" and r.owner_id == 7 for r in rooms)


async def test_group_id_is_unique(repo: RoomsRepository, clean_rooms: None) -> None:
    await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=7, language="uz", group_id=_UZ_GROUP
    )
    # Two labs pointing at one chat would make `by_group_id` ambiguous forever.
    with pytest.raises(asyncpg.UniqueViolationError):
        await repo.create(
            owner_kind=OwnerKind.LAB, owner_id=8, language="ru", group_id=_UZ_GROUP
        )


async def test_by_group_id_returns_none_for_an_unknown_chat(
    repo: RoomsRepository, clean_rooms: None
) -> None:
    assert await repo.by_group_id(-1_009_999_999_999) is None


async def test_by_group_id_finds_the_room_an_update_came_from(
    repo: RoomsRepository, clean_rooms: None
) -> None:
    room_id = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=7, language="uz", group_id=_UZ_GROUP
    )
    found = await repo.by_group_id(_UZ_GROUP)
    assert found is not None
    assert found.id == room_id
    assert found.ref.language == "uz"
    assert found.ref.group_id == _UZ_GROUP


async def test_active_for_skips_inactive_rooms(
    repo: RoomsRepository, test_pool: asyncpg.Pool, clean_rooms: None
) -> None:
    live = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=7, language="uz", group_id=_UZ_GROUP
    )
    dead = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=7, language="ru", group_id=_RU_GROUP
    )
    await test_pool.execute(
        "UPDATE call_bot.rooms SET is_active = false WHERE id = $1", dead
    )
    assert [r.id for r in await repo.active_for(OwnerKind.LAB, 7)] == [live]


async def test_another_owners_rooms_are_not_returned(
    repo: RoomsRepository, clean_rooms: None
) -> None:
    await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=7, language="uz", group_id=_UZ_GROUP
    )
    await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=8, language="uz", group_id=_RU_GROUP
    )
    assert [r.owner_id for r in await repo.active_for(OwnerKind.LAB, 7)] == [7]


async def test_every_room_of_a_kind_is_readable_without_an_owner(
    repo: RoomsRepository, clean_rooms: None
) -> None:
    # The mirror needs "every lab room", not one lab's — hence the optional owner.
    await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=7, language="uz", group_id=_UZ_GROUP
    )
    await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=8, language="ru", group_id=_RU_GROUP
    )
    assert len(await repo.active_for(OwnerKind.LAB)) == 2


async def test_the_doctor_kind_shares_the_table_without_colliding(
    repo: RoomsRepository, clean_rooms: None
) -> None:
    await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=7, language="uz", group_id=_UZ_GROUP
    )
    await repo.create(
        owner_kind=OwnerKind.DOCTOR, owner_id=7, language="uz", group_id=_RU_GROUP
    )
    assert len(await repo.active_for(OwnerKind.LAB, 7)) == 1
    assert len(await repo.active_for(OwnerKind.DOCTOR, 7)) == 1


async def test_the_invite_link_is_stored_and_read_back(
    repo: RoomsRepository, clean_rooms: None
) -> None:
    room_id = await repo.create(
        owner_kind=OwnerKind.LAB, owner_id=7, language="uz", group_id=_UZ_GROUP
    )
    assert (await repo.by_group_id(_UZ_GROUP)).invite_link is None  # type: ignore[union-attr]
    await repo.set_invite_link(room_id, "https://t.me/+abc")
    assert (await repo.by_group_id(_UZ_GROUP)).invite_link == "https://t.me/+abc"  # type: ignore[union-attr]
