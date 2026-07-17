"""EventCandidateDoctorSink — the potential-side adapter of the reverse
`CandidateDoctorSink` port (ф5 §4.1): real-DB verdict event writes,
append-only supersede (latest-wins is the FOLD's job, not the writer's)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import asyncpg
import pytest
from structlog.testing import capture_logs

from apps.potential.adapters.doctor_sink import EventCandidateDoctorSink
from apps.potential.models.enums import EventType
from apps.potential.repositories.candidate_events_repo import (
    CandidateEventsRepository,
)
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from db.migrate import run_migrations
from libs.doctor_link import (
    DoctorVerdictKind,
    DoctorVerdictRecord,
    VerdictPlanStep,
)
from tests.conftest import create_test_contact_pg

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _seed_contact(pool: asyncpg.Pool) -> int:
    await run_migrations(pool)
    contact = await create_test_contact_pg(pool, name="Verdict Girl")
    return contact.id


async def _verdict_events(pool: asyncpg.Pool, contact_id: int) -> list:  # type: ignore[type-arg]
    evs = await CandidateEventsRepository(pool).get_for_contact(contact_id)
    return [e for e in evs if e.event_type == EventType.DOCTOR_VERDICT]


async def _write_cure_first(
    sink: EventCandidateDoctorSink, contact_id: int
) -> None:
    await sink.doctor_verdict(
        DoctorVerdictRecord(
        contact_id=contact_id,
        case_id=11,
        doctor_id=2,
        round_no=1,
        program="surrogate",
        duty="surrogate_verdict",
        kind=DoctorVerdictKind.CURE_FIRST,
        motivation="анемия — гемоглобин 90",
        reason_code="hemoglobin",
        evidence_file_ids=["f-oak"],
        evidence_file_nos=[3],
        plan=[
            VerdictPlanStep(
                order=1,
                step="treatment",
                text_ru="Феррум Лек 1 таб × 2 р/день, 1 месяц",
                text_uz="Ferrum Lek 1 tab × 2 marta kuniga, 1 oy",
                closing=False,
                drug="Феррум Лек",
                dose="1 таб × 2 р/день",
                duration="1 месяц",
            ),
            VerdictPlanStep(
                order=2,
                step="analyses",
                text_ru="ОАК повторно после курса",
                text_uz="Kursdan keyin UQT qayta",
                closing=True,
            ),
        ],
        clinician_id=555,
        clinician_kind="doctor",
        created_by=555,
        )
    )


async def test_doctor_message_second_insert_with_same_group_key_returns_first_id(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # f8a §4.6: the (event_type, group_key) existence check makes doctor_message
    # idempotent — a second call with the same group_key returns the first id and
    # writes no duplicate row.
    cid = await _seed_contact(test_pool)
    sink = EventCandidateDoctorSink(
        test_pool, dispatch=AsyncMock(spec=DoctorDispatchService)
    )
    kw: dict = {  # type: ignore[type-arg]
        "contact_id": cid,
        "recipient": "manager",
        "case_id": 11,
        "doctor_id": 2,
        "text_ru": "Пусть уточнит",
        "text_uz": "",
        "sender_name": "Иванова",
        "file_ids": [],
        "topic_message_id": 610,
        "group_key": 900,
        "answers_event_id": None,
        "dialog_id": None,
        "created_by": 555,
    }
    first = await sink.doctor_message(**kw)
    with capture_logs() as logs:
        second = await sink.doctor_message(**kw)
    assert second == first  # the first event id, not a new one
    assert any(e["event"] == "doctor_sink_message_duplicate_skipped" for e in logs)
    rows = await test_pool.fetch(
        "SELECT id FROM call_bot.candidate_events"
        " WHERE contact_id=$1 AND payload->>'group_key'='900'",
        cid,
    )
    assert len(rows) == 1  # exactly one event


async def test_doctor_verdict_writes_the_exact_payload_shape(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    cid = await _seed_contact(test_pool)
    sink = EventCandidateDoctorSink(
        test_pool, dispatch=AsyncMock(spec=DoctorDispatchService)
    )

    with capture_logs() as logs:
        await _write_cure_first(sink, cid)

    evs = await _verdict_events(test_pool, cid)
    assert len(evs) == 1
    p = evs[0].payload
    assert p["send_id"] is None  # not send-scoped; case/round are the keys
    assert p["case_id"] == 11
    assert p["doctor_id"] == 2
    assert p["round_no"] == 1
    assert p["program"] == "surrogate"
    assert p["duty"] == "surrogate_verdict"
    assert p["kind"] == "cure_first"
    assert p["motivation"] == "анемия — гемоглобин 90"
    assert p["reason_code"] == "hemoglobin"
    assert p["evidence_file_ids"] == ["f-oak"]
    assert p["evidence_file_nos"] == [3]
    assert p["clinician_id"] == 555
    assert p["clinician_kind"] == "doctor"
    assert p["plan"] == [
        {
            "order": 1,
            "step": "treatment",
            "text_ru": "Феррум Лек 1 таб × 2 р/день, 1 месяц",
            "text_uz": "Ferrum Lek 1 tab × 2 marta kuniga, 1 oy",
            "drug": "Феррум Лек",
            "dose": "1 таб × 2 р/день",
            "duration": "1 месяц",
            "closing": False,
        },
        {
            "order": 2,
            "step": "analyses",
            "text_ru": "ОАК повторно после курса",
            "text_uz": "Kursdan keyin UQT qayta",
            "drug": None,
            "dose": None,
            "duration": None,
            "closing": True,
        },
    ]
    assert evs[0].created_by == 555  # the acting human's telegram id
    assert any(e["event"] == "doctor_sink_verdict_written" for e in logs)


async def test_second_verdict_on_same_round_appends(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # NO dedup/skip: a second verdict on the same round is a legal SUPERSEDE
    # (latest-wins §4.16-B5) — append-only, both rows stay in history.
    cid = await _seed_contact(test_pool)
    sink = EventCandidateDoctorSink(
        test_pool, dispatch=AsyncMock(spec=DoctorDispatchService)
    )

    await _write_cure_first(sink, cid)
    await _write_cure_first(sink, cid)

    evs = await _verdict_events(test_pool, cid)
    assert len(evs) == 2
