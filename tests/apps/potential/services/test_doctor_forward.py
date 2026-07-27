"""ф6 T8 — the donor-slice forward: duty-scoped marks, supplement, sweep, sink."""

from __future__ import annotations

from datetime import timedelta
from typing import Any, cast
from unittest.mock import AsyncMock

import asyncpg
import pytest
from structlog.testing import capture_logs

from apps.potential.adapters.doctor_sink import EventCandidateDoctorSink
from apps.potential.services.doctor_dispatch import (
    DoctorDispatchService,
    drain_pending_dispatch_tasks,
)
from libs.doctor_link import (
    DispatchResult,
    DoctorLinkDuty,
    DoctorVerdictKind,
    DoctorVerdictRecord,
)

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _seed_contact(pool: asyncpg.Pool, program: str) -> int:
    contact_id = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, program_type) VALUES ('Girl', $1) "
        "RETURNING id",
        program,
    )
    return cast(int, contact_id)


async def _seed_primary_send(pool: asyncpg.Pool, contact_id: int, send_id: int) -> None:
    await pool.execute(
        "INSERT INTO call_bot.candidate_events "
        "(contact_id, event_type, payload, created_by) "
        "VALUES ($1,'sent_to_doctor',$2,0)",
        contact_id,
        {"send_id": send_id, "duty": "surrogate_verdict", "case_id": 1, "round_no": 1},
    )


def _dispatcher(duty: DoctorLinkDuty = "donor_verdict") -> AsyncMock:
    d = AsyncMock()
    d.dispatch_case.return_value = DispatchResult(
        case_id=9, doctor_id=2, round_no=1, duty=duty, slots=(("amh", "АМГ"),)
    )
    return d


async def _donor_rows(pool: asyncpg.Pool, contact_id: int) -> list[dict[str, Any]]:
    rows = await pool.fetch(
        "SELECT payload FROM call_bot.candidate_events "
        "WHERE contact_id=$1 AND event_type='sent_to_doctor' "
        "AND payload->>'duty'='donor_verdict'",
        contact_id,
    )
    return [r["payload"] for r in rows]


async def test_d1_mark_does_not_suppress_the_forward(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    cid = await _seed_contact(test_pool, "surrogate_donor")
    await _seed_primary_send(test_pool, cid, 10)  # a d1 (surrogate_verdict) mark
    svc = DoctorDispatchService(test_pool, _dispatcher())
    ok = await svc.forward_to_doctor(
        contact_id=cid, verdict_payload={"motivation": "ok", "plan": []}
    )
    assert ok is True
    donor = await _donor_rows(test_pool, cid)
    assert len(donor) == 1 and donor[0]["send_id"] == 10
    assert donor[0]["duty"] == "donor_verdict"


async def test_forward_calls_dispatch_with_donor_duty_and_the_whole_set(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    cid = await _seed_contact(test_pool, "surrogate_donor")
    await _seed_primary_send(test_pool, cid, 10)
    dispatcher = _dispatcher()
    svc = DoctorDispatchService(test_pool, dispatcher)
    await svc.forward_to_doctor(
        contact_id=cid, verdict_payload={"motivation": "ok", "plan": []}
    )
    kwargs = dispatcher.dispatch_case.await_args.kwargs
    assert kwargs["duty"] == "donor_verdict"
    assert kwargs["send_id"] == 10


async def test_forward_supplement_has_doctor_name_motivation_plan(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    cid = await _seed_contact(test_pool, "surrogate_donor")
    await _seed_primary_send(test_pool, cid, 10)
    did = await test_pool.fetchval(
        "INSERT INTO call_bot.doctor_partners (full_name, medical_role, telegram_id) "
        "VALUES ('Иванов А.', 'gynecologist', 555) RETURNING id"
    )
    dispatcher = _dispatcher()
    svc = DoctorDispatchService(test_pool, dispatcher)
    await svc.forward_to_doctor(
        contact_id=cid,
        verdict_payload={
            "doctor_id": did,
            "motivation": "низкий риск",
            "plan": [{"text_ru": "пересдать мазок"}],
        },
    )
    supp = dispatcher.dispatch_case.await_args.kwargs["supplement"]
    assert "Иванов А." in supp
    assert "низкий риск" in supp
    assert "пересдать мазок" in supp


async def test_forward_is_idempotent(test_pool: asyncpg.Pool, cleanup_pg: None) -> None:
    cid = await _seed_contact(test_pool, "surrogate_donor")
    await _seed_primary_send(test_pool, cid, 10)
    dispatcher = _dispatcher()
    svc = DoctorDispatchService(test_pool, dispatcher)
    await svc.forward_to_doctor(
        contact_id=cid, verdict_payload={"motivation": "ok", "plan": []}
    )
    with capture_logs() as logs:
        ok = await svc.forward_to_doctor(
            contact_id=cid, verdict_payload={"motivation": "ok", "plan": []}
        )
    assert ok is True
    assert dispatcher.dispatch_case.await_count == 1
    assert any(e["event"] == "doctor_forward_skipped_duplicate" for e in logs)


async def test_sweep_forwards_missing_donor_verdict(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    cid = await _seed_contact(test_pool, "surrogate_donor")
    await _seed_primary_send(test_pool, cid, 10)
    # an approved d1 verdict, backdated past the in-flight window so the sweep sees it
    await test_pool.execute(
        "INSERT INTO call_bot.candidate_events "
        "(contact_id, event_type, payload, created_by, created_at) "
        "VALUES ($1,'doctor_verdict',$2,0, now() - interval '5 minutes')",
        cid,
        {
            "duty": "surrogate_verdict",
            "kind": "approved",
            "program": "surrogate_donor",
            "motivation": "ok",
            "plan": [],
        },
    )
    svc = DoctorDispatchService(test_pool, _dispatcher())
    await svc.run_sweep_once()
    assert len(await _donor_rows(test_pool, cid)) == 1


async def test_sweep_forwards_a_preliminary_approved_verdict(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """Owner 2026-07-26: «предварительно одобрена» is a non-reject — the belt
    re-sends her like approved/cure_first (fix-5 widens to ANY verdict)."""
    cid = await _seed_contact(test_pool, "surrogate_donor")
    await _seed_primary_send(test_pool, cid, 10)
    await test_pool.execute(
        "INSERT INTO call_bot.candidate_events "
        "(contact_id, event_type, payload, created_by, created_at) "
        "VALUES ($1,'doctor_verdict',$2,0, now() - interval '5 minutes')",
        cid,
        {
            "duty": "surrogate_verdict",
            "kind": "preliminary_approved",
            "program": "surrogate_donor",
            "motivation": "предварительно подходит",
            "plan": [{"step": "analyses", "text": "АМГ"}],
        },
    )
    svc = DoctorDispatchService(test_pool, _dispatcher())
    await svc.run_sweep_once()
    assert len(await _donor_rows(test_pool, cid)) == 1


def _record(cid: int, *, kind: DoctorVerdictKind, program: str) -> DoctorVerdictRecord:
    return DoctorVerdictRecord(
        contact_id=cid,
        case_id=1,
        doctor_id=2,
        round_no=1,
        program=program,  # type: ignore[arg-type]
        duty="surrogate_verdict",
        kind=kind,
        motivation="reason",
        reason_code="other",
        evidence_file_ids=["f1"],
        evidence_file_nos=[1],
        plan=[],
        clinician_id=2,
        clinician_kind="doctor",
        created_by=0,
    )


async def test_sink_forwards_on_approved_surrogate_donor(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    cid = await _seed_contact(test_pool, "surrogate_donor")
    dispatch = AsyncMock(spec=DoctorDispatchService)
    sink = EventCandidateDoctorSink(test_pool, dispatch=dispatch)
    await sink.doctor_verdict(
        _record(cid, kind=DoctorVerdictKind.APPROVED, program="surrogate_donor")
    )
    await drain_pending_dispatch_tasks()
    dispatch.forward_to_doctor.assert_awaited_once()


async def test_sink_forwards_a_rejected_queen_instantly_too(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """Post-work INVERSION (reviewer fan-out): the instant path excluded
    REJECTED on the ф6-era comment «the reject→donor-try forward is fired by
    record_donor_answer» — a node T14 deleted in this same phase. T15 widened
    the SWEEP to ANY verdict (owner: «отказал первый — второму карточка ВСЁ
    РАВНО едет автоматом») but the sink kept the dead exclusion, leaving
    rejects the only kind riding the 5-minute belt instead of the instant
    path. This test used to be the (REJECTED, surrogate_donor) row of
    test_sink_does_not_forward."""
    cid = await _seed_contact(test_pool, "surrogate_donor")
    dispatch = AsyncMock(spec=DoctorDispatchService)
    sink = EventCandidateDoctorSink(test_pool, dispatch=dispatch)
    await sink.doctor_verdict(
        _record(cid, kind=DoctorVerdictKind.REJECTED, program="surrogate_donor")
    )
    await drain_pending_dispatch_tasks()
    dispatch.forward_to_doctor.assert_awaited_once()


@pytest.mark.parametrize(
    ("kind", "program"),
    [
        (DoctorVerdictKind.APPROVED, "surrogate"),  # pure surrogate never forwards
        (DoctorVerdictKind.APPROVED, "donor"),  # pure donor never forwards
    ],
)
async def test_sink_does_not_forward(
    kind: DoctorVerdictKind,
    program: str,
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    cid = await _seed_contact(test_pool, program)
    dispatch = AsyncMock(spec=DoctorDispatchService)
    sink = EventCandidateDoctorSink(test_pool, dispatch=dispatch)
    await sink.doctor_verdict(_record(cid, kind=kind, program=program))
    await drain_pending_dispatch_tasks()
    dispatch.forward_to_doctor.assert_not_awaited()


async def test_sweep_forwards_a_rejected_verdict_too(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """fix-5 INVERSION (F2-68 case-4, owner 2026-07-26): «отказал первый —
    второму карточка ВСЁ РАВНО едет автоматом: его программа — его решение».

    This test used to assert the opposite — that `rejected` stayed OUT of the
    belt, because the reject→donor-try forward was `record_donor_answer`'s job.
    That node retires (T14) and the sweep now covers every verdict kind."""
    cid = await _seed_contact(test_pool, "surrogate_donor")
    await _seed_primary_send(test_pool, cid, 10)
    await test_pool.execute(
        "INSERT INTO call_bot.candidate_events "
        "(contact_id, event_type, payload, created_by, created_at) "
        "VALUES ($1,'doctor_verdict',$2,0, now() - interval '5 minutes')",
        cid,
        {
            "duty": "surrogate_verdict",
            "kind": "rejected",
            "program": "surrogate_donor",
            "motivation": "анемия",
            "plan": [],
        },
    )
    svc = DoctorDispatchService(test_pool, _dispatcher())
    await svc.run_sweep_once()
    assert await _donor_rows(test_pool, cid) != []


async def test_sweep_honors_the_in_flight_window_boundary(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """Post-work pin (reviewer fan-out): every seeded verdict in this module is
    backdated far past _IN_FLIGHT_WINDOW, so a broken `HAVING max(created_at) <
    $1` (wrong operator or interval) passed every test. Inside the 2-minute
    window the sweep must SKIP the row (the inline attempt owns it); past it,
    forward."""
    payload = {
        "duty": "surrogate_verdict",
        "kind": "rejected",
        "program": "surrogate_donor",
        "motivation": "анемия",
        "plan": [],
    }
    insert = (
        "INSERT INTO call_bot.candidate_events "
        "(contact_id, event_type, payload, created_by, created_at) "
        "VALUES ($1,'doctor_verdict',$2,0, now() - $3::interval)"
    )
    fresh = await _seed_contact(test_pool, "surrogate_donor")
    await _seed_primary_send(test_pool, fresh, 10)
    await test_pool.execute(insert, fresh, payload, timedelta(minutes=1))
    stale = await _seed_contact(test_pool, "surrogate_donor")
    await _seed_primary_send(test_pool, stale, 11)
    await test_pool.execute(insert, stale, payload, timedelta(minutes=3))
    svc = DoctorDispatchService(test_pool, _dispatcher())
    await svc.run_sweep_once()
    assert await _donor_rows(test_pool, fresh) == []  # inside the window: skipped
    assert await _donor_rows(test_pool, stale) != []  # past the window: forwarded
