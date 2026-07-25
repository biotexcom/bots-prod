"""DoctorDispatchService.dispatch_one — trigger, idempotency, failure (real PG)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import asyncpg
import pytest
from structlog.testing import capture_logs

from apps.potential.services.doctor_dispatch import DoctorDispatchService
from libs.doctor_link import (
    DispatchResult,
    DoctorLinkDuty,
    DoctorNotConfiguredError,
)

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _seed_contact(pool: asyncpg.Pool, program: str | None = "surrogate") -> int:
    contact_id: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, program_type) VALUES ('Girl', $1) "
        "RETURNING id",
        program,
    )
    return contact_id


def _dispatcher(duty: DoctorLinkDuty = "surrogate_verdict") -> AsyncMock:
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
    rows: list[asyncpg.Record] = await pool.fetch(
        "SELECT payload FROM call_bot.candidate_events "
        "WHERE contact_id=$1 AND event_type='sent_to_doctor'",
        contact_id,
    )
    return rows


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


async def test_round_kind_is_primary_for_a_normal_first_send(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """fix-4 F2-64 regression guard. The live failure was UPSTREAM of the
    questionnaire: round 1 was mislabelled `secondary`, and the composer's
    `if anketa_items and round_kind != "secondary"` therefore SKIPPED her
    questionnaire — so the doctor could not reject on it. fix-1's idempotency
    layer closed the duplicate-post mechanism that mislabel rode on; this pins
    the label itself so it cannot come back unnoticed."""
    contact_id = await _seed_contact(test_pool)
    svc = DoctorDispatchService(test_pool, _dispatcher())
    assert await svc._round_kind_for_send(contact_id, 10) == "primary"


async def test_round_kind_is_stable_across_repeated_reads(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    contact_id = await _seed_contact(test_pool)
    svc = DoctorDispatchService(test_pool, _dispatcher())
    first = await svc._round_kind_for_send(contact_id, 10)
    second = await svc._round_kind_for_send(contact_id, 10)
    assert first == second == "primary"


async def test_round_kind_is_secondary_only_for_a_real_retake(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    contact_id = await _seed_contact(test_pool)
    await test_pool.execute(
        "INSERT INTO call_bot.candidate_events "
        "(contact_id, event_type, payload, created_by) VALUES ($1,'sent_to_lab',$2,0)",
        contact_id,
        {"send_id": 10, "is_retake": True},
    )
    svc = DoctorDispatchService(test_pool, _dispatcher())
    assert await svc._round_kind_for_send(contact_id, 10) == "secondary"
    # …and a DIFFERENT send of the same girl stays primary
    assert await svc._round_kind_for_send(contact_id, 11) == "primary"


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


# ---- T15: the retry sweep -------------------------------------------------


async def _seed_collected(
    pool: asyncpg.Pool, contact_id: int, send_id: int, minutes_ago: int
) -> None:
    from datetime import timedelta

    from libs.core.timezone import now_tashkent

    collected_at = now_tashkent() - timedelta(minutes=minutes_ago)
    await pool.execute(
        "INSERT INTO call_bot.candidate_events "
        "(contact_id, event_type, payload, created_by, created_at) "
        "VALUES ($1, 'analyses_collected', $2, 0, $3)",
        contact_id,
        {"send_id": send_id},
        collected_at,
    )


async def test_sweep_dispatches_pending_past_the_window(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    contact_id = await _seed_contact(test_pool)
    await _seed_collected(test_pool, contact_id, send_id=10, minutes_ago=3)
    svc = DoctorDispatchService(test_pool, _dispatcher())

    dispatched = await svc.run_sweep_once()
    assert dispatched == 1
    assert len(await _sent_rows(test_pool, contact_id)) == 1


async def test_sweep_skips_rows_inside_the_in_flight_window(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    contact_id = await _seed_contact(test_pool)
    await _seed_collected(test_pool, contact_id, send_id=10, minutes_ago=1)
    dispatcher = _dispatcher()
    svc = DoctorDispatchService(test_pool, dispatcher)

    dispatched = await svc.run_sweep_once()
    assert dispatched == 0  # < 2 min → the inline attempt owns it
    dispatcher.dispatch_case.assert_not_awaited()


async def test_sweep_escalates_stuck_row_then_recovers(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    contact_id = await _seed_contact(test_pool)
    await _seed_collected(test_pool, contact_id, send_id=10, minutes_ago=130)
    dispatcher = AsyncMock()
    dispatcher.dispatch_case.side_effect = DoctorNotConfiguredError("no primary")
    svc = DoctorDispatchService(test_pool, dispatcher)

    with capture_logs() as logs:
        assert await svc.run_sweep_once() == 0
    stuck = [e for e in logs if e["event"] == "doctor_dispatch_stuck"]
    assert stuck and stuck[0]["contact_id"] == contact_id
    assert await _sent_rows(test_pool, contact_id) == []  # still pending

    # the owner seeds the registry → the next sweep dispatches (never lost)
    dispatcher.dispatch_case.side_effect = None
    dispatcher.dispatch_case.return_value = DispatchResult(
        case_id=1,
        doctor_id=2,
        round_no=1,
        duty="surrogate_verdict",
        slots=(("blood", "Кровь"),),
    )
    assert await svc.run_sweep_once() == 1
    assert len(await _sent_rows(test_pool, contact_id)) == 1


async def test_sweep_isolates_a_failing_item_and_keeps_going(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """One girl blowing up must not cost the others their dispatch: the sweep is
    the ONLY thing standing between a stuck girl and silence, so its per-item
    `except` has to be real. An unexpected error is logged (error topic) and the
    loop moves on."""
    boom_id = await _seed_contact(test_pool)
    ok_id = await _seed_contact(test_pool)
    await _seed_collected(test_pool, boom_id, send_id=10, minutes_ago=3)
    await _seed_collected(test_pool, ok_id, send_id=11, minutes_ago=3)

    dispatcher = _dispatcher()
    calls: list[int] = []

    async def _dispatch(**kwargs: object) -> DispatchResult:
        send_id = kwargs["send_id"]
        assert isinstance(send_id, int)
        calls.append(send_id)
        if send_id == 10:
            raise RuntimeError("doctor group vanished")
        return DispatchResult(
            case_id=1, doctor_id=2, round_no=1, duty="surrogate_verdict", slots=()
        )

    dispatcher.dispatch_case.side_effect = _dispatch
    svc = DoctorDispatchService(test_pool, dispatcher)

    with capture_logs() as logs:
        dispatched = await svc.run_sweep_once()

    assert dispatched == 1  # the healthy girl still went
    assert sorted(calls) == [10, 11]  # and the failure did not abort the loop
    assert await _sent_rows(test_pool, ok_id) != []
    assert await _sent_rows(test_pool, boom_id) == []
    failed = [e for e in logs if e["event"] == "doctor_sweep_item_failed"]
    assert failed and failed[0]["contact_id"] == boom_id


async def test_a_second_round_is_dispatched_even_though_round_one_was_sent(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """The dedup is per SEND, not per girl. A repeat girl gets a new `send_id`
    for her second delivery round; if `_already_sent` matched on `contact_id`
    alone she would be silently skipped — `dispatch_one` returning True without
    ever calling the dispatcher, so the doctor never receives round 2 and no
    error is raised. Every prior test used one send_id per contact, so dropping
    the `payload->>'send_id'` filter kept the suite green."""
    contact_id = await _seed_contact(test_pool)
    dispatcher = _dispatcher()
    svc = DoctorDispatchService(test_pool, dispatcher)

    assert await svc.dispatch_one(contact_id=contact_id, send_id=10) is True
    dispatcher.dispatch_case.reset_mock()

    assert await svc.dispatch_one(contact_id=contact_id, send_id=20) is True
    dispatcher.dispatch_case.assert_awaited_once()  # round 2 really went

    rows = await _sent_rows(test_pool, contact_id)
    assert sorted(r["payload"]["send_id"] for r in rows) == [10, 20]


# ── ф5а T11: the per-(contact,send) dispatch lock (pure-unit, mock pool) ──────

import asyncio  # noqa: E402
from typing import Any  # noqa: E402
from unittest.mock import MagicMock, patch  # noqa: E402

from apps.potential.services.doctor_dispatch import _DISPATCH_LOCKS  # noqa: E402

_MODULE = "apps.potential.services.doctor_dispatch"


def _slow_dispatcher(calls: list[dict[str, Any]], *, delay: float = 0.05) -> MagicMock:
    async def slow_dispatch(**kw: Any) -> Any:
        calls.append(kw)
        await asyncio.sleep(delay)
        return MagicMock(
            case_id=1, doctor_id=10, round_no=1, duty="surrogate_verdict", slots=()
        )

    dispatcher = MagicMock()
    dispatcher.dispatch_case = slow_dispatch
    return dispatcher


async def test_two_concurrent_triggers_deliver_exactly_once() -> None:
    """ф5а №8: the unlocked pre-side-effect SELECT let two concurrent triggers
    (inline fire_dispatch + the */5 sweep) double-post one girl to her doctor."""
    pool = MagicMock()
    # T1: sent?·pseud·is_retake · then T2: sent? (991 → already-sent skip)
    pool.fetchval = AsyncMock(side_effect=[None, None, None, 991])
    pool.fetchrow = AsyncMock(return_value={"name": "X", "program_type": "surrogate"})
    pool.execute = AsyncMock()
    calls: list[dict[str, Any]] = []
    dispatcher = _slow_dispatcher(calls)
    with patch(f"{_MODULE}.CandidateEventsRepository") as repo:
        repo.return_value.get_for_contact = AsyncMock(return_value=[])
        svc = DoctorDispatchService(pool, dispatcher)
        first, second = await asyncio.gather(
            svc.dispatch_one(contact_id=1, send_id=5),
            svc.dispatch_one(contact_id=1, send_id=5),
        )
    assert (first, second) == (True, True)
    assert len(calls) == 1  # exactly ONE delivery
    pool.execute.assert_awaited_once()  # exactly ONE SENT_TO_DOCTOR


async def test_lock_entry_survives_while_a_waiter_is_queued() -> None:
    """ф5а post-work (reviewer TOCTOU): `release()` wakes a waiter via call_soon,
    so the holder's `finally` runs while the waiter is still suspended. The entry
    must NOT be pruned then — a third trigger in that gap would mint a SECOND
    lock for the same key and reopen the double-dispatch window."""
    pool = MagicMock()
    t2_gate = asyncio.Event()
    fetchval_answers = iter([None, None, None])  # T1: sent? · pseudonym · is_retake

    async def fetchval(*a: Any, **kw: Any) -> Any:
        try:
            return next(fetchval_answers)
        except StopIteration:
            await t2_gate.wait()  # T2's sent? probe — held so the test can look
            return 991

    pool.fetchval = fetchval
    pool.fetchrow = AsyncMock(return_value={"name": "X", "program_type": "surrogate"})
    pool.execute = AsyncMock()
    gate = asyncio.Event()
    calls: list[dict[str, Any]] = []

    async def gated_dispatch(**kw: Any) -> Any:
        calls.append(kw)
        await gate.wait()
        return MagicMock(
            case_id=1, doctor_id=10, round_no=1, duty="surrogate_verdict", slots=()
        )

    dispatcher = MagicMock()
    dispatcher.dispatch_case = gated_dispatch
    with patch(f"{_MODULE}.CandidateEventsRepository") as repo:
        repo.return_value.get_for_contact = AsyncMock(return_value=[])
        svc = DoctorDispatchService(pool, dispatcher)
        t1 = asyncio.create_task(svc.dispatch_one(contact_id=1, send_id=5))
        while not calls:  # T1 is inside the dispatcher, holding the lock
            await asyncio.sleep(0)
        t2 = asyncio.create_task(svc.dispatch_one(contact_id=1, send_id=5))
        await asyncio.sleep(0.01)  # T2 is now a queued waiter
        gate.set()
        await t1
        # T1's finally ran with T2 still referenced — the entry must survive.
        assert (1, 5) in _DISPATCH_LOCKS
        t2_gate.set()
        assert await t2 is True
    assert (1, 5) not in _DISPATCH_LOCKS  # last reference gone → pruned
    assert len(calls) == 1  # exactly ONE delivery


async def test_lock_entry_is_pruned_after_release() -> None:
    pool = MagicMock()
    pool.fetchval = AsyncMock(side_effect=[None, None, None])  # sent?·pseud·is_retake
    pool.fetchrow = AsyncMock(return_value={"name": "X", "program_type": "surrogate"})
    pool.execute = AsyncMock()
    with patch(f"{_MODULE}.CandidateEventsRepository") as repo:
        repo.return_value.get_for_contact = AsyncMock(return_value=[])
        svc = DoctorDispatchService(pool, _slow_dispatcher([], delay=0))
        await svc.dispatch_one(contact_id=42, send_id=7)
    assert (42, 7) not in _DISPATCH_LOCKS  # un-contended → pruned


async def test_different_keys_do_not_serialize() -> None:
    entered: list[float] = []
    exited: list[float] = []

    async def timed_dispatch(**kw: Any) -> Any:
        entered.append(asyncio.get_running_loop().time())
        await asyncio.sleep(0.05)
        exited.append(asyncio.get_running_loop().time())
        return MagicMock(
            case_id=1, doctor_id=10, round_no=1, duty="surrogate_verdict", slots=()
        )

    dispatcher = MagicMock()
    dispatcher.dispatch_case = timed_dispatch
    pool = MagicMock()
    pool.fetchval = AsyncMock(return_value=None)
    pool.fetchrow = AsyncMock(return_value={"name": "X", "program_type": "surrogate"})
    pool.execute = AsyncMock()
    with patch(f"{_MODULE}.CandidateEventsRepository") as repo:
        repo.return_value.get_for_contact = AsyncMock(return_value=[])
        svc = DoctorDispatchService(pool, dispatcher)
        await asyncio.gather(
            svc.dispatch_one(contact_id=1, send_id=5),
            svc.dispatch_one(contact_id=2, send_id=6),  # DIFFERENT key
        )
    # both dispatches were in flight at the same time (no serialization).
    assert max(entered) < min(exited)


async def test_dispatch_one_retake_writes_secondary_round_kind(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """ф6 T9: a re-take SENT_TO_LAB (is_retake) dispatches a secondary round."""
    contact_id = await _seed_contact(test_pool)
    await test_pool.execute(
        "INSERT INTO call_bot.candidate_events "
        "(contact_id, event_type, payload, created_by) "
        "VALUES ($1,'sent_to_lab',$2,0)",
        contact_id,
        {"send_id": 10, "is_retake": True},
    )
    svc = DoctorDispatchService(test_pool, _dispatcher())
    await svc.dispatch_one(contact_id=contact_id, send_id=10)
    rows = await _sent_rows(test_pool, contact_id)
    assert rows[0]["payload"]["round_kind"] == "secondary"
