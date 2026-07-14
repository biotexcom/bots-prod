"""DoctorCaseRepository — get_or_create, CAS snapshot, sweep, events (real PG)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta

import asyncpg
import pytest

from apps.doctor.models.enums import DoctorCaseEventType, RoundKind
from apps.doctor.models.snapshot import CaseRound, DoctorCaseSnapshot
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from libs.core.timezone import now_tashkent

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _seed_contact(pool: asyncpg.Pool, name: str = "Girl") -> int:
    contact_id: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name) VALUES ($1) RETURNING id", name
    )
    return contact_id


async def _seed_doctor(pool: asyncpg.Pool, telegram_id: int = 700) -> int:
    doctor_id: int = await pool.fetchval(
        "INSERT INTO call_bot.doctor_partners "
        "(full_name, medical_role, telegram_id) VALUES ('Dr', 'gynecologist', $1) "
        "RETURNING id",
        telegram_id,
    )
    return doctor_id


async def test_get_or_create_is_idempotent(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    repo = DoctorCaseRepository(db_pool)

    first = await repo.get_or_create(contact_id=contact_id, doctor_id=doctor_id)
    second = await repo.get_or_create(contact_id=contact_id, doctor_id=doctor_id)
    assert first.id == second.id
    assert first.contact_id == contact_id
    assert first.topic_thread_id is None


async def test_apply_to_snapshot_persists_and_returns(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(contact_id=contact_id, doctor_id=doctor_id)

    def mutate(snap: DoctorCaseSnapshot) -> DoctorCaseSnapshot:
        return snap.model_copy(
            update={"rounds": [CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=42)]}
        )

    returned = await repo.apply_to_snapshot(case.id, mutate)
    assert len(returned.rounds) == 1 and returned.rounds[0].send_id == 42
    reread = await repo.read_snapshot(case.id)
    assert reread.rounds[0].send_id == 42


async def test_apply_to_snapshot_serializes_concurrent_writers(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(contact_id=contact_id, doctor_id=doctor_id)

    def append(
        send_id: int,
    ) -> Callable[[DoctorCaseSnapshot], DoctorCaseSnapshot]:
        def _mutate(snap: DoctorCaseSnapshot) -> DoctorCaseSnapshot:
            rounds = [
                *snap.rounds,
                CaseRound(
                    no=len(snap.rounds) + 1, kind=RoundKind.PRIMARY, send_id=send_id
                ),
            ]
            return snap.model_copy(update={"rounds": rounds})

        return _mutate

    await asyncio.gather(
        repo.apply_to_snapshot(case.id, append(1)),
        repo.apply_to_snapshot(case.id, append(2)),
    )
    final = await repo.read_snapshot(case.id)
    assert {r.send_id for r in final.rounds} == {1, 2}  # neither clobbered


async def test_set_topic_thread_writes_event(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(contact_id=contact_id, doctor_id=doctor_id)

    await repo.set_topic_thread(case.id, 321, created_by=555)
    got = await repo.get(case.id)
    assert got is not None and got.topic_thread_id == 321
    events = await db_pool.fetch(
        "SELECT event_type FROM call_bot.doctor_case_events WHERE case_id=$1", case.id
    )
    assert [e["event_type"] for e in events] == [DoctorCaseEventType.TOPIC_CREATED]


async def test_overdue_topics_excludes_pending_question(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    repo = DoctorCaseRepository(db_pool)
    live = await repo.get_or_create(contact_id=contact_id, doctor_id=doctor_id)
    await repo.set_topic_thread(live.id, 100, created_by=1)

    contact2 = await _seed_contact(db_pool, "Girl2")
    pending = await repo.get_or_create(contact_id=contact2, doctor_id=doctor_id)
    await repo.set_topic_thread(pending.id, 200, created_by=1)
    await db_pool.execute(
        "UPDATE call_bot.doctor_cases SET pending_question=true WHERE id=$1", pending.id
    )

    cutoff = now_tashkent() + timedelta(hours=1)
    rows = await repo.overdue_topics(cutoff)
    case_ids = {r.case_id for r in rows}
    assert live.id in case_ids
    assert pending.id not in case_ids  # partial-index predicate excludes it


async def test_mark_topic_swept_nulls_thread_and_events(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(contact_id=contact_id, doctor_id=doctor_id)
    await repo.set_topic_thread(case.id, 321, created_by=1)

    await repo.mark_topic_swept(case.id)
    got = await repo.get(case.id)
    assert got is not None and got.topic_thread_id is None
    types = [
        e["event_type"]
        for e in await db_pool.fetch(
            "SELECT event_type FROM call_bot.doctor_case_events "
            "WHERE case_id=$1 ORDER BY id",
            case.id,
        )
    ]
    assert types == [DoctorCaseEventType.TOPIC_CREATED, DoctorCaseEventType.TOPIC_SWEPT]
