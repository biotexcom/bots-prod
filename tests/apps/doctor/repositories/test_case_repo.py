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

    first = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )
    second = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )
    assert first.id == second.id
    assert first.contact_id == contact_id
    assert first.topic_thread_id is None


async def test_apply_to_snapshot_persists_and_returns(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )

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
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )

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
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )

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
    live = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )
    await repo.set_topic_thread(live.id, 100, created_by=1)

    contact2 = await _seed_contact(db_pool, "Girl2")
    pending = await repo.get_or_create(
        contact_id=contact2, doctor_id=doctor_id, group_db_id=None
    )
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
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )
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


# ── ф5 verdict reads (real PG) ────────────────────────────────────────────────
# These three are the rebuild's and the tap-guard's source of truth. Mock-based
# tests cannot see their SQL semantics: a Post-work mutation (`ORDER BY id DESC`
# → `ASC`) survived the whole suite until these landed.


async def _verdict_event(
    repo: DoctorCaseRepository, case_id: int, *, round_no: int, kind: str, text: str
) -> None:
    await repo.insert_event(
        case_id,
        DoctorCaseEventType.VERDICT_COMMITTED,
        {
            "round_no": round_no,
            "kind": kind,
            "text": text,
            "tail": "",
            "glyphs": "🟢",
        },
        created_by=700,
    )


async def test_latest_verdict_committed_is_the_newest_not_the_first(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """§4.8 latest-wins: the doctor may change his mind — a rebuilt topic must
    re-post his NEWEST verdict, never the superseded one."""
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )

    await _verdict_event(repo, case.id, round_no=1, kind="rejected", text="Отказ.")
    await _verdict_event(repo, case.id, round_no=1, kind="approved", text="Годна.")

    latest = await repo.latest_verdict_committed(case.id)
    assert latest is not None
    assert latest.kind == "approved"  # the SECOND one — not the first
    assert latest.text == "Годна."


async def test_latest_verdict_committed_is_none_before_any_verdict(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )

    assert await repo.latest_verdict_committed(case.id) is None


async def test_has_verdict_committed_is_scoped_to_the_round(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """G6: the tap guard asks per ROUND — round 2 must still be open after
    round 1 was decided, or a repeat girl could never be judged again."""
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )

    await _verdict_event(repo, case.id, round_no=1, kind="approved", text="Годна.")

    assert await repo.has_verdict_committed(case.id, 1) is True
    assert await repo.has_verdict_committed(case.id, 2) is False


async def test_by_thread_is_scoped_to_the_group_s_doctors(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """A thread id is unique per GROUP only: the same number in the other doctor's
    group must not resolve to this girl (hand-off GOTCHA — always pass the group's
    doctor ids)."""
    contact_id = await _seed_contact(db_pool)
    mine = await _seed_doctor(db_pool, telegram_id=701)
    other = await _seed_doctor(db_pool, telegram_id=702)
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=mine, group_db_id=None
    )
    await repo.set_topic_thread(case.id, 4242, created_by=1)

    found = await repo.by_thread(4242, frozenset({mine}))
    assert found is not None and found.id == case.id

    # the SAME thread number, asked for the other group's doctors → not her
    assert await repo.by_thread(4242, frozenset({other})) is None


async def _seed_group(pool: asyncpg.Pool, tg_group_id: int = -1001) -> int:
    group_id: int = await pool.fetchval(
        "INSERT INTO call_bot.doctor_groups (tg_group_id, label) "
        "VALUES ($1, 'doctor_1') RETURNING id",
        tg_group_id,
    )
    return group_id


async def test_get_or_create_persists_group_db_id_and_by_thread_reads_it(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """ф5а §4.9: the routed group is written on INSERT, survives re-entry, and
    rides back through by_thread — the two-group routing truth."""
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    group_db_id = await _seed_group(db_pool)
    repo = DoctorCaseRepository(db_pool)

    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=group_db_id
    )
    assert case.group_db_id == group_db_id
    # re-entry keeps the value (ON CONFLICT DO NOTHING).
    again = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )
    assert again.id == case.id
    assert again.group_db_id == group_db_id

    await db_pool.execute(
        "UPDATE call_bot.doctor_cases SET topic_thread_id=$2 WHERE id=$1", case.id, 77
    )
    by_thread = await repo.by_thread(77, frozenset({doctor_id}))
    assert by_thread is not None and by_thread.group_db_id == group_db_id


async def test_set_pending_question_holds_then_releases_the_sweep(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # f9 §4.3 item 16: an unanswered question holds the topic, and the 12h
    # clock restarts from the answer (the setter touches last_activity_at).
    contact_id = await _seed_contact(db_pool)
    doctor_id = await _seed_doctor(db_pool)
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )
    await repo.set_topic_thread(case.id, 100, created_by=1)
    await db_pool.execute(
        "UPDATE call_bot.doctor_cases SET last_activity_at = now() - interval '2 days' "
        "WHERE id=$1",
        case.id,
    )
    cutoff = now_tashkent() - timedelta(hours=12)

    await repo.set_pending_question(case.id, value=True)
    assert case.id not in {r.case_id for r in await repo.overdue_topics(cutoff)}

    await repo.set_pending_question(case.id, value=False)
    # The clear TOUCHES the case, so the clock counts from the answer — the
    # 2-day-old idleness must NOT make it instantly sweepable.
    assert case.id not in {r.case_id for r in await repo.overdue_topics(cutoff)}
    fresh = await repo.get(case.id)
    assert fresh is not None
    assert fresh.pending_question is False
