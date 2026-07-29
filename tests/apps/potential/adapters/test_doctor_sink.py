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
    PreEntryRuling,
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


async def _write_cure_first(sink: EventCandidateDoctorSink, contact_id: int) -> None:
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


async def _write_question(pool: asyncpg.Pool, contact_id: int) -> int:
    """The manager's question event the ruling will answer (f9 §4.2)."""
    event_id: int = await pool.fetchval(
        "INSERT INTO call_bot.candidate_events "
        "(contact_id, event_type, payload, created_by) "
        "VALUES ($1, $2, $3, $4) RETURNING id",
        contact_id,
        EventType.DOCTOR_MESSAGE.value,
        {
            "direction": "manager",
            "section": "doctor",
            "text_ru": "можно ли её?",
            "topic_message_id": 4242,
            "question": {"kind": "pre_entry", "program": "surrogate", "repeat": None},
        },
        777,
    )
    return event_id


def _ruling(contact_id: int, **over: object) -> PreEntryRuling:
    base: dict[str, object] = {
        "contact_id": contact_id,
        "case_id": 11,
        "program": "surrogate",
        "answer": "no",
        "when_date": None,
        "condition": None,
        "motivation": "гипертония",
        "note": None,
        "full_ru": "Вопрос: можно ли её? / Ответ: нельзя — гипертония",
        "full_uz": "Savol: mumkinmi? / Javob: mumkin emas — gipertoniya",
        "clinician_id": 555,
        "clinician_kind": "doctor",
        "group_key": 900,
        "created_by": 777,
        "dialog_id": None,
    }
    base.update(over)
    return PreEntryRuling(**base)  # type: ignore[arg-type]


async def _events_of(pool: asyncpg.Pool, contact_id: int, kind: EventType) -> list:  # type: ignore[type-arg]
    evs = await CandidateEventsRepository(pool).get_for_contact(contact_id)
    return [e for e in evs if e.event_type == kind]


async def test_pre_entry_ruling_records_the_answer_and_stays_out_of_the_thread(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """Change 16 item 4: the ruling is a DECISION, and the card states it.

    Until now it ALSO landed as a thread message the manager had to acknowledge
    with [Прочитано] — the very split the owner asked to remove («вердикт не
    должен быть тут ниже, он должен быть в аккордеоне»). The ruling event and the
    answered-question id are unchanged; only the thread copy is gone.
    """
    cid = await _seed_contact(test_pool)
    question_id = await _write_question(test_pool, cid)
    sink = EventCandidateDoctorSink(
        test_pool, dispatch=AsyncMock(spec=DoctorDispatchService)
    )

    event_id, answered = await sink.pre_entry_decision(_ruling(cid))

    assert answered == question_id
    rulings = await _events_of(test_pool, cid, EventType.PRE_ENTRY_DECISION)
    assert len(rulings) == 1
    assert rulings[0].id == event_id
    assert rulings[0].payload["question_event_id"] == question_id
    assert rulings[0].payload["answer"] == "no"
    assert rulings[0].payload["motivation"] == "гипертония"

    inbox = [
        e
        for e in await _events_of(test_pool, cid, EventType.DOCTOR_MESSAGE)
        if e.payload.get("direction") == "doctor"
    ]
    assert inbox == []


async def test_a_press_retry_still_writes_exactly_one_ruling(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """The press stays idempotent on the RULING itself — the inbox dedup that
    used to carry that guarantee went with the thread copy (change 16 item 4)."""
    cid = await _seed_contact(test_pool)
    await _write_question(test_pool, cid)
    sink = EventCandidateDoctorSink(
        test_pool, dispatch=AsyncMock(spec=DoctorDispatchService)
    )

    first, _ = await sink.pre_entry_decision(_ruling(cid))
    second, _ = await sink.pre_entry_decision(_ruling(cid))

    inbox = [
        e
        for e in await _events_of(test_pool, cid, EventType.DOCTOR_MESSAGE)
        if e.payload.get("direction") == "doctor"
    ]
    assert inbox == []
    # Latest-wins: a re-press supersedes rather than duplicating the ANSWER the
    # manager reads — the fold reads the newest ruling for the question.
    assert second > first


async def test_a_ruling_without_an_open_question_is_still_recorded(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # Tolerant by design (clarify 3): the ruling IS the record; only the inbox
    # step is skipped.
    cid = await _seed_contact(test_pool)
    sink = EventCandidateDoctorSink(
        test_pool, dispatch=AsyncMock(spec=DoctorDispatchService)
    )

    event_id, answered = await sink.pre_entry_decision(_ruling(cid, answer="yes"))

    assert answered is None
    assert event_id
    inbox = [
        e
        for e in await _events_of(test_pool, cid, EventType.DOCTOR_MESSAGE)
        if e.payload.get("direction") == "doctor"
    ]
    assert inbox == []


async def test_a_cancelled_question_is_not_answered_by_a_later_ruling(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    cid = await _seed_contact(test_pool)
    question_id = await _write_question(test_pool, cid)
    await test_pool.execute(
        "INSERT INTO call_bot.candidate_events "
        "(contact_id, event_type, payload, created_by) VALUES ($1, $2, $3, $4)",
        cid,
        EventType.DOCTOR_QUESTION_CANCELLED.value,
        {"question_event_id": question_id, "full_ru": "передумали"},
        777,
    )
    sink = EventCandidateDoctorSink(
        test_pool, dispatch=AsyncMock(spec=DoctorDispatchService)
    )

    _event_id, answered = await sink.pre_entry_decision(_ruling(cid))

    assert answered is None


async def test_repeat_entry_ruling_also_answers_the_question(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # f9 §4.6: repeat-entry parity — the shipped f7 tool only wrote the event.
    cid = await _seed_contact(test_pool)
    question_id = await _write_question(test_pool, cid)
    sink = EventCandidateDoctorSink(
        test_pool, dispatch=AsyncMock(spec=DoctorDispatchService)
    )

    _, answered_id = await sink.repeat_entry_decision(
        contact_id=cid,
        case_id=11,
        round_no=0,
        answer="yes",
        when_date=None,
        note=None,
        clinician_id=555,
        clinician_kind="nurse",
        created_by=777,
        dialog_id=None,
        full_ru="Вопрос: можно повторно? / Ответ: можно",
        full_uz="Savol: qayta mumkinmi? / Javob: mumkin",
        group_key=901,
    )

    # The answered id RETURNS to the caller — the doctor-side repaint +
    # sweep-release cascade reads it (mirror of pre_entry_decision).
    assert answered_id == question_id
    rulings = await _events_of(test_pool, cid, EventType.REPEAT_ENTRY_DECISION)
    assert rulings[0].payload["question_event_id"] == question_id
    # Change 16 item 4 — the repeat-entry twin of the pre-entry read: a ruling
    # is a decision, and the card states it. No thread copy.
    inbox = [
        e
        for e in await _events_of(test_pool, cid, EventType.DOCTOR_MESSAGE)
        if e.payload.get("direction") == "doctor"
    ]
    assert inbox == []
