"""ф6 T7 — EventDonorTrySink: preconditions + the «yes» branch (real PG)."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import asyncpg
import pytest

from apps.potential.adapters.donor_try_sink import EventDonorTrySink
from apps.potential.services.doctor_dispatch import (
    DoctorDispatchService,
    drain_pending_dispatch_tasks,
)

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _seed_contact(pool: asyncpg.Pool, program: str) -> int:
    contact_id: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, program_type) VALUES ('Girl', $1) "
        "RETURNING id",
        program,
    )
    return contact_id


async def _seed_d1_reject(pool: asyncpg.Pool, contact_id: int) -> None:
    await pool.execute(
        "INSERT INTO call_bot.candidate_events "
        "(contact_id, event_type, payload, created_by) "
        "VALUES ($1,'doctor_verdict',$2,0)",
        contact_id,
        {
            "duty": "surrogate_verdict",
            "kind": "rejected",
            "program": "surrogate_donor",
            "motivation": "низкий АМГ",
            "plan": [],
        },
    )


async def test_preconditions_report_reject_and_open_gate(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # testing.md #16: preconditions compute the donor age gate off the business
    # clock — freeze it so the age math is deterministic.
    monkeypatch.setattr(
        "apps.potential.adapters.donor_try_sink.business_today",
        lambda: date(2026, 7, 15),
    )
    cid = await _seed_contact(test_pool, "surrogate_donor")
    await _seed_d1_reject(test_pool, cid)
    sink = EventDonorTrySink(test_pool, AsyncMock(spec=DoctorDispatchService))
    pre = await sink.donor_try_preconditions(cid)
    assert pre.latest_d1_rejected is True
    assert pre.donor_age_gate_open is True
    assert pre.effective_program == "surrogate_donor"


async def test_preconditions_no_reject_when_none(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    cid = await _seed_contact(test_pool, "surrogate_donor")
    sink = EventDonorTrySink(test_pool, AsyncMock(spec=DoctorDispatchService))
    pre = await sink.donor_try_preconditions(cid)
    assert pre.latest_d1_rejected is False


async def test_record_yes_switches_program_writes_event_and_forwards(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    cid = await _seed_contact(test_pool, "surrogate_donor")
    await _seed_d1_reject(test_pool, cid)
    dispatch = AsyncMock(spec=DoctorDispatchService)
    sink = EventDonorTrySink(test_pool, dispatch)

    await sink.record_donor_try_yes(
        contact_id=cid, case_id=1, dialog_id=99, created_by=555
    )
    await drain_pending_dispatch_tasks()

    program = await test_pool.fetchval(
        "SELECT program_type FROM call_bot.contacts WHERE id=$1", cid
    )
    assert program == "donor"

    switched = await test_pool.fetchrow(
        "SELECT payload FROM call_bot.candidate_events "
        "WHERE contact_id=$1 AND event_type='program_switched'",
        cid,
    )
    assert switched is not None
    assert switched["payload"]["decided_by"] == "doctor"
    assert switched["payload"]["prev_program"] == "surrogate_donor"

    dispatch.forward_donor_slice.assert_awaited_once()


async def test_record_yes_without_reject_payload_switches_but_skips_forward(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # Post-work (silent-failure): the program still switches to donor, but with
    # no d1 reject on file the beltless forward must NOT fire — and it must not
    # blow up. (record_donor_try_yes is normally reached only after the tool
    # verified a reject; this guards the "shouldn't happen" race.)
    cid = await _seed_contact(test_pool, "surrogate_donor")  # NO reject seeded
    dispatch = AsyncMock(spec=DoctorDispatchService)
    sink = EventDonorTrySink(test_pool, dispatch)

    await sink.record_donor_try_yes(
        contact_id=cid, case_id=1, dialog_id=99, created_by=555
    )
    await drain_pending_dispatch_tasks()

    program = await test_pool.fetchval(
        "SELECT program_type FROM call_bot.contacts WHERE id=$1", cid
    )
    assert program == "donor"
    dispatch.forward_donor_slice.assert_not_awaited()
