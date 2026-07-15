"""DoctorOverdueTopicSource — idle cases → OverdueTopic (ф4 T17, real PG)."""

from __future__ import annotations

from datetime import timedelta

import asyncpg
import pytest

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.topic_sweep_source import (
    DoctorOverdueTopicSource,
    case_id_from_key,
)
from libs.core.timezone import now_tashkent

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def test_case_id_from_key_roundtrip() -> None:
    assert case_id_from_key("case:42") == 42


async def test_overdue_maps_idle_case_to_topic(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id = await db_pool.fetchval(
        "INSERT INTO call_bot.contacts (name) VALUES ('Girl') RETURNING id"
    )
    doctor_id = await db_pool.fetchval(
        "INSERT INTO call_bot.doctor_partners (full_name, medical_role, telegram_id) "
        "VALUES ('Dr', 'gynecologist', 555) RETURNING id"
    )
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )
    await repo.set_topic_thread(case.id, 321, created_by=1)
    # age the case past the 12 h idle TTL
    await db_pool.execute(
        "UPDATE call_bot.doctor_cases"
        " SET last_activity_at = now() - interval '13 hours' WHERE id=$1",
        case.id,
    )
    registry = DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=1, tg_group_id=-100, label=DoctorGroupLabel.DOCTOR_1
            ),
        ),
        duties=(
            DutyRow(
                duty_id=1,
                doctor_id=doctor_id,
                doctor_telegram_id=555,
                doctor_full_name="Dr",
                duty=DoctorDutyKind.SURROGATE_VERDICT,
                group_db_id=1,
                tg_group_id=-100,
                is_primary=True,
            ),
        ),
    )
    source = DoctorOverdueTopicSource(repo, registry)

    items = await source.overdue(now_tashkent() + timedelta(hours=1))
    overdue = [i for i in items if i.key == f"case:{case.id}"]
    assert len(overdue) == 1
    assert overdue[0].group_id == -100
    assert overdue[0].thread_id == 321
    assert overdue[0].is_deletable is True
