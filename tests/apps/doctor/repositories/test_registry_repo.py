"""DoctorRegistryRepository — registry load + nurse membership (real PG)."""

from __future__ import annotations

import asyncpg
import pytest

from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _seed_group(pool: asyncpg.Pool, *, tg_group_id: int, label: str) -> int:
    group_id: int = await pool.fetchval(
        "INSERT INTO call_bot.doctor_groups (tg_group_id, label) "
        "VALUES ($1, $2) RETURNING id",
        tg_group_id,
        label,
    )
    return group_id


async def _seed_partner(pool: asyncpg.Pool, *, telegram_id: int, name: str) -> int:
    partner_id: int = await pool.fetchval(
        "INSERT INTO call_bot.doctor_partners "
        "(full_name, medical_role, telegram_id) VALUES ($1, 'gynecologist', $2) "
        "RETURNING id",
        name,
        telegram_id,
    )
    return partner_id


async def _seed_duty(
    pool: asyncpg.Pool,
    *,
    doctor_id: int,
    group_id: int,
    duty: str,
    is_primary: bool = True,
    is_active: bool = True,
) -> int:
    duty_id: int = await pool.fetchval(
        "INSERT INTO call_bot.doctor_duties "
        "(doctor_id, duty, group_id, is_primary, is_active) "
        "VALUES ($1, $2, $3, $4, $5) RETURNING id",
        doctor_id,
        duty,
        group_id,
        is_primary,
        is_active,
    )
    return duty_id


async def test_load_maps_rows_and_primary_for(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    gid = await _seed_group(db_pool, tg_group_id=-1001, label="doctor_1")
    did = await _seed_partner(db_pool, telegram_id=555, name="Dr. Test")
    await _seed_duty(db_pool, doctor_id=did, group_id=gid, duty="surrogate_verdict")

    registry = await DoctorRegistryRepository(db_pool).load()

    assert registry.group_ids() == frozenset({-1001})
    cfg = registry.config_for(-1001)
    assert cfg is not None and cfg.label is DoctorGroupLabel.DOCTOR_1
    primary = registry.primary_for(DoctorDutyKind.SURROGATE_VERDICT)
    assert primary is not None
    assert primary.doctor_telegram_id == 555
    assert primary.tg_group_id == -1001
    assert registry.duty_holder_ids(-1001) == frozenset({555})
    assert registry.primary_for(DoctorDutyKind.DONOR_VERDICT) is None


async def test_load_excludes_inactive_partner_and_group(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    gid = await _seed_group(db_pool, tg_group_id=-1002, label="doctor_1")
    did = await _seed_partner(db_pool, telegram_id=556, name="Inactive")
    await db_pool.execute(
        "UPDATE call_bot.doctor_partners SET is_active=false WHERE id=$1", did
    )
    await _seed_duty(db_pool, doctor_id=did, group_id=gid, duty="surrogate_verdict")

    registry = await DoctorRegistryRepository(db_pool).load()
    assert registry.primary_for(DoctorDutyKind.SURROGATE_VERDICT) is None


async def test_is_nurse_of_group_true_and_false(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    gid = await _seed_group(db_pool, tg_group_id=-1003, label="doctor_1")
    did = await _seed_partner(db_pool, telegram_id=557, name="Dr. Nurse-Owner")
    await _seed_duty(db_pool, doctor_id=did, group_id=gid, duty="surrogate_verdict")
    nid = await db_pool.fetchval(
        "INSERT INTO call_bot.nurses (full_name, telegram_id) "
        "VALUES ('Nadia', 999) RETURNING id"
    )
    await db_pool.execute(
        "INSERT INTO call_bot.doctor_nurse (doctor_id, nurse_id) VALUES ($1, $2)",
        did,
        nid,
    )

    repo = DoctorRegistryRepository(db_pool)
    assert await repo.is_nurse_of_group(group_db_id=gid, telegram_id=999) is True
    assert await repo.is_nurse_of_group(group_db_id=gid, telegram_id=111) is False


async def test_db_refuses_a_second_active_primary_for_one_duty(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """§4.10: exactly ONE active primary per duty — the registry's `primary_for`
    returns the first match and would silently pick a coin-flip winner if the DB
    ever allowed two. The partial unique index is that guarantee; this pins it."""
    group_id: int = await db_pool.fetchval(
        "INSERT INTO call_bot.doctor_groups (tg_group_id, label) "
        "VALUES (-100777, 'doctor_1') RETURNING id"
    )
    first: int = await db_pool.fetchval(
        "INSERT INTO call_bot.doctor_partners (full_name, medical_role, telegram_id) "
        "VALUES ('Dr One', 'gynecologist', 901) RETURNING id"
    )
    second: int = await db_pool.fetchval(
        "INSERT INTO call_bot.doctor_partners (full_name, medical_role, telegram_id) "
        "VALUES ('Dr Two', 'gynecologist', 902) RETURNING id"
    )
    await db_pool.execute(
        "INSERT INTO call_bot.doctor_duties (doctor_id, duty, group_id) "
        "VALUES ($1, 'surrogate_verdict', $2)",
        first,
        group_id,
    )

    with pytest.raises(asyncpg.UniqueViolationError):
        await db_pool.execute(
            "INSERT INTO call_bot.doctor_duties (doctor_id, duty, group_id) "
            "VALUES ($1, 'surrogate_verdict', $2)",
            second,
            group_id,
        )
