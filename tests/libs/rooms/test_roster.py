"""`RoomRoster` against real Postgres (plan T25, clarify log C3/C18)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import asyncpg
import pytest
import pytest_asyncio

from libs.models.enums import SpeakerRole
from libs.rooms.roster import RoomRoster

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_LAB = 7
_OTHER_LAB = 8


@pytest_asyncio.fixture(loop_scope="session")
async def clean_people(test_pool: asyncpg.Pool) -> None:
    await test_pool.execute("DELETE FROM call_bot.lab_partner_operators")
    await test_pool.execute("DELETE FROM call_bot.lab_partners")
    await test_pool.execute("DELETE FROM call_bot.doctor_nurse")
    await test_pool.execute("DELETE FROM call_bot.doctor_partners")
    await test_pool.execute("DELETE FROM call_bot.nurses")
    await test_pool.execute("DELETE FROM call_bot.managers")
    for lab_id in (_LAB, _OTHER_LAB):
        await test_pool.execute(
            """
            INSERT INTO call_bot.lab_partners (id, name, language, group_id)
            OVERRIDING SYSTEM VALUE
            VALUES ($1, 'Lab', 'uz', $2)
            """,
            lab_id,
            -100_000 - lab_id,
        )


@pytest_asyncio.fixture(loop_scope="session")
async def roster(test_pool: asyncpg.Pool) -> RoomRoster:
    return RoomRoster(test_pool)


async def _operator(pool: asyncpg.Pool, telegram_id: int, lab_id: int = _LAB) -> None:
    await pool.execute(
        "INSERT INTO call_bot.lab_partner_operators (lab_id, telegram_id) "
        "VALUES ($1, $2)",
        lab_id,
        telegram_id,
    )


async def _manager(
    pool: asyncpg.Pool, telegram_id: int, *, role: str = "manager", active: bool = True
) -> None:
    await pool.execute(
        "INSERT INTO call_bot.managers (telegram_id, pseudonym, role, is_active) "
        "VALUES ($1, 'P', $2, $3)",
        telegram_id,
        role,
        active,
    )


async def _doctor(
    pool: asyncpg.Pool, telegram_id: int, *, medical_role: str = "gynecologist"
) -> None:
    await pool.execute(
        "INSERT INTO call_bot.doctor_partners (full_name, medical_role, telegram_id) "
        "VALUES ('D', $1, $2)",
        medical_role,
        telegram_id,
    )


async def _nurse(pool: asyncpg.Pool, telegram_id: int) -> None:
    await pool.execute(
        "INSERT INTO call_bot.nurses (full_name, telegram_id) VALUES ('N', $1)",
        telegram_id,
    )


async def test_lab_operator_of_this_lab_is_allowed(
    roster: RoomRoster, test_pool: asyncpg.Pool, clean_people: None
) -> None:
    await _operator(test_pool, 111)
    assert await roster.is_allowed(_LAB, 111) is True
    assert await roster.role_of(_LAB, 111) is SpeakerRole.LAB_OPERATOR


async def test_operator_of_another_lab_is_refused(
    roster: RoomRoster, test_pool: asyncpg.Pool, clean_people: None
) -> None:
    await _operator(test_pool, 222, lab_id=_OTHER_LAB)
    assert await roster.is_allowed(_LAB, 222) is False


async def test_manager_doctor_nurse_are_allowed(
    roster: RoomRoster, test_pool: asyncpg.Pool, clean_people: None
) -> None:
    await _manager(test_pool, 301)
    await _doctor(test_pool, 302)
    await _nurse(test_pool, 303)
    for telegram_id in (301, 302, 303):
        assert await roster.is_allowed(_LAB, telegram_id) is True


async def test_inactive_manager_is_refused(
    roster: RoomRoster, test_pool: asyncpg.Pool, clean_people: None
) -> None:
    await _manager(test_pool, 401, active=False)
    assert await roster.is_allowed(_LAB, 401) is False


async def test_stranger_is_refused(
    roster: RoomRoster, test_pool: asyncpg.Pool, clean_people: None
) -> None:
    assert await roster.is_allowed(_LAB, 999_999) is False
    assert await roster.role_of(_LAB, 999_999) is None


@pytest.mark.parametrize(
    ("seed", "expected"),
    [
        ("operator", SpeakerRole.LAB_OPERATOR),
        ("manager", SpeakerRole.MANAGER),
        ("trainee", SpeakerRole.MANAGER),
        ("owner", SpeakerRole.OWNER),
        ("doctor", SpeakerRole.DOCTOR),
        ("chief_doctor", SpeakerRole.CHIEF_DOCTOR),
        ("nurse", SpeakerRole.NURSE),
    ],
)
async def test_role_of_maps_every_source_to_its_speaker_role(
    roster: RoomRoster,
    test_pool: asyncpg.Pool,
    clean_people: None,
    seed: str,
    expected: SpeakerRole,
) -> None:
    person = 500
    if seed == "operator":
        await _operator(test_pool, person)
    elif seed in ("manager", "trainee", "owner"):
        await _manager(test_pool, person, role=seed)
    elif seed == "doctor":
        await _doctor(test_pool, person)
    elif seed == "chief_doctor":
        await _doctor(test_pool, person, medical_role="chief_doctor")
    else:
        await _nurse(test_pool, person)
    assert await roster.role_of(_LAB, person) is expected


async def test_a_person_in_two_tables_reads_as_the_clinical_role(
    roster: RoomRoster, test_pool: asyncpg.Pool, clean_people: None
) -> None:
    # A doctor who also holds a manager row is a DOCTOR in the room.
    await _doctor(test_pool, 601)
    await _manager(test_pool, 601)
    assert await roster.role_of(_LAB, 601) is SpeakerRole.DOCTOR


async def test_one_query_per_check() -> None:
    # Membership runs on EVERY update into a room — four round-trips there would
    # be four round-trips per message.
    pool = AsyncMock(spec=asyncpg.Pool)
    pool.fetchrow.return_value = {"telegram_id": 1, "role": "manager", "rank": 4}
    assert await RoomRoster(pool).is_allowed(_LAB, 1) is True
    assert pool.fetchrow.await_count == 1
    assert pool.fetch.await_count == 0


async def test_members_lists_everyone_once_with_their_role(
    roster: RoomRoster, test_pool: asyncpg.Pool, clean_people: None
) -> None:
    await _operator(test_pool, 701)
    await _manager(test_pool, 702)
    await _doctor(test_pool, 703, medical_role="chief_doctor")
    await _nurse(test_pool, 704)
    await _manager(test_pool, 703)  # the doctor also holds a manager row

    members = await roster.members(_LAB)

    assert [m.telegram_id for m in members] == [701, 702, 703, 704]
    by_id = {m.telegram_id: m.role for m in members}
    assert by_id[701] is SpeakerRole.LAB_OPERATOR
    assert by_id[702] is SpeakerRole.MANAGER
    assert by_id[703] is SpeakerRole.CHIEF_DOCTOR  # clinical role wins
    assert by_id[704] is SpeakerRole.NURSE


async def test_members_of_a_lab_excludes_another_labs_operators(
    roster: RoomRoster, test_pool: asyncpg.Pool, clean_people: None
) -> None:
    await _operator(test_pool, 801)
    await _operator(test_pool, 802, lab_id=_OTHER_LAB)
    assert [m.telegram_id for m in await roster.members(_LAB)] == [801]
