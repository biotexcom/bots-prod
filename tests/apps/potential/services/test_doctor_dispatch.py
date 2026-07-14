"""DoctorDispatchService.dispatch_one — trigger, idempotency, failure (real PG)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import asyncpg
import pytest
from structlog.testing import capture_logs

from apps.potential.services.doctor_dispatch import DoctorDispatchService
from libs.doctor_link import DispatchResult, DoctorNotConfiguredError

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _seed_contact(pool: asyncpg.Pool, program: str | None = "surrogate") -> int:
    return await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, program_type) VALUES ('Girl', $1) "
        "RETURNING id",
        program,
    )


def _dispatcher(duty: str = "surrogate_verdict") -> AsyncMock:
    d = AsyncMock()
    d.dispatch_case.return_value = DispatchResult(
        case_id=1,
        doctor_id=2,
        round_no=1,
        duty=duty,
        slots=(("blood", "Кровь"),),
    )
    return d


async def _sent_rows(pool: asyncpg.Pool, contact_id: int) -> list[asyncpg.Record]:
    return await pool.fetch(
        "SELECT payload FROM call_bot.candidate_events "
        "WHERE contact_id=$1 AND event_type='sent_to_doctor'",
        contact_id,
    )


async def test_dispatch_one_writes_sent_to_doctor(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    contact_id = await _seed_contact(test_pool)
    dispatcher = _dispatcher()
    svc = DoctorDispatchService(test_pool, dispatcher)

    ok = await svc.dispatch_one(contact_id=contact_id, send_id=10)
    assert ok is True
    rows = await _sent_rows(test_pool, contact_id)
    assert len(rows) == 1
    payload = rows[0]["payload"]
    assert payload["duty"] == "surrogate_verdict"
    assert payload["send_id"] == 10
    assert payload["case_id"] == 1
    assert payload["round_kind"] == "primary"
    assert payload["slots"] == [{"slot_id": "blood", "label_ru": "Кровь"}]


async def test_dispatch_one_is_idempotent(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    contact_id = await _seed_contact(test_pool)
    dispatcher = _dispatcher()
    svc = DoctorDispatchService(test_pool, dispatcher)

    await svc.dispatch_one(contact_id=contact_id, send_id=10)
    with capture_logs() as logs:
        ok = await svc.dispatch_one(contact_id=contact_id, send_id=10)
    assert ok is True
    assert dispatcher.dispatch_case.await_count == 1  # not re-dispatched
    assert any(e["event"] == "doctor_dispatch_skipped_duplicate" for e in logs)
    assert len(await _sent_rows(test_pool, contact_id)) == 1


async def test_dispatch_one_not_configured_returns_false_no_row(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    contact_id = await _seed_contact(test_pool)
    dispatcher = AsyncMock()
    dispatcher.dispatch_case.side_effect = DoctorNotConfiguredError("no primary")
    svc = DoctorDispatchService(test_pool, dispatcher)

    with capture_logs() as logs:
        ok = await svc.dispatch_one(contact_id=contact_id, send_id=10)
    assert ok is False
    assert await _sent_rows(test_pool, contact_id) == []
    assert any(e["event"] == "doctor_dispatch_failed" for e in logs)


async def test_dispatch_one_no_program_returns_false(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    contact_id = await _seed_contact(test_pool, program=None)
    dispatcher = _dispatcher()
    svc = DoctorDispatchService(test_pool, dispatcher)

    with capture_logs() as logs:
        ok = await svc.dispatch_one(contact_id=contact_id, send_id=10)
    assert ok is False
    dispatcher.dispatch_case.assert_not_awaited()
    failed = [e for e in logs if e["event"] == "doctor_dispatch_failed"]
    assert failed and failed[0]["reason"] == "no_program"
