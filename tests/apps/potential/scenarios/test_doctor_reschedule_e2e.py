"""E2E: doctor-1st reschedule compound chain through the real dispatcher.

Click [📅 Перенести] on the 🥼 chain → type a reason → CLI normalizes →
[✅ Подтвердить] (stage 1 — must write ZERO events) → calendar pick (stage 2)
→ `reschedule_doctor` writes ACTION_EXTENDED → main card reposts. This locks
the handler glue the fold/service tests cannot see: the FSM reason stash
(`reason_full_ru/uz`) written at confirm and read at the calendar step, and
the `previous_event_id` sourced from the card's chain head.

Second test locks the stage-2 race guard: a verdict landing mid-flow closes
the chain → the calendar click writes nothing and reposts the fresh main card
(no dead screen — logging.md §5).
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import asyncpg
import pytest

from apps.potential.features.potential_pipeline.callbacks import (
    PotListOpen,
    TrackBSub,
    TrackBSubAction,
)
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from db.migrate import run_migrations
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.engine.claude_process_manager import StreamEvent
from libs.telegram.calendar import CalendarAct, CalendarCallback
from libs.templates.main_keyboard import TabSwitch
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TID = 70_007
_REASON = "Врач заболел, приём переносится."
_NOW = date(2026, 6, 30)


async def _fake_send(
    chat_id: int, prompt: str, **_kw: Any
) -> AsyncIterator[StreamEvent]:
    await asyncio.sleep(0)
    yield StreamEvent(kind="end", text=_REASON)


async def _seed_active_doctor_1st(
    test_pool: asyncpg.Pool,
) -> tuple[int, int, CandidateEventsRepository]:
    """Contact in pipeline with an ACTIVE 🥼 chain; returns (cid, sched_id, repo)."""
    contact = await create_test_contact_pg(test_pool, name="Doctor Resched E2E")
    await test_pool.execute(
        "UPDATE call_bot.contacts SET status = 'hot', assigned_to = $1, "
        "pipeline_added_at = now() WHERE id = $2",
        _TID,
        contact.id,
    )
    repo = CandidateEventsRepository(test_pool)
    await repo.append(
        contact_id=contact.id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_by=_TID,
    )
    sched_id = await repo.append(
        contact_id=contact.id,
        event_type=EventType.ACTION_SCHEDULED,
        payload={"kind": "doctor_1st", "scheduled_date": "2026-06-15"},
        created_by=_TID,
    )
    return contact.id, sched_id, repo


async def _drive_to_calendar(e2e_bot: Any, contact_id: int) -> None:
    """/start → potential tab → open card → 📅 Перенести → reason → confirm."""
    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)
    pm.send = _fake_send
    pm.is_alive = lambda _tid: True

    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(TabSwitch(to="potential").pack())
    await e2e_bot.click_button(PotListOpen(contact_id=contact_id).pack())
    await e2e_bot.click_button(
        TrackBSub(
            action=TrackBSubAction.DOCTOR1_RESCHEDULE, contact_id=contact_id
        ).pack()
    )
    await e2e_bot.send_message(_REASON)
    await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CONFIRM).pack())


async def test_doctor_reschedule_full_chain(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee
    await run_migrations(test_pool)
    cid, sched_id, repo = await _seed_active_doctor_1st(test_pool)

    await _drive_to_calendar(e2e_bot, cid)

    # Stage 1 (confirm) must have written ZERO events — partial-flow safety
    # (handlers.md §37): abandoning here must leave no orphan ACTION_EXTENDED.
    events = await repo.get_for_contact(cid)
    assert not [e for e in events if e.event_type == EventType.ACTION_EXTENDED]

    # Stage 2: pick the new date on the calendar.
    await e2e_bot.click_button(
        CalendarCallback(act=CalendarAct.day, year=2026, month=7, day=3).pack()
    )

    # The reschedule persisted with the FSM-stashed reason and chained off the
    # seeded schedule head — extension_count 1, date moved, head moved.
    events = await repo.get_for_contact(cid)
    ext = [e for e in events if e.event_type == EventType.ACTION_EXTENDED]
    assert len(ext) == 1
    assert ext[0].payload["previous_event_id"] == sched_id
    assert ext[0].payload["new_scheduled_date"] == "2026-07-03"
    assert ext[0].payload["full_ru"] == _REASON

    state = compute_doctor_1st(events, now=_NOW)
    assert state.kind == TrackBStageKind.ACTIVE
    assert state.scheduled_date == date(2026, 7, 3)
    assert state.scheduled_event_id == ext[0].id  # head moved
    assert state.extension_count == 1


async def test_doctor_reschedule_race_guard_writes_nothing_and_reposts(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee
    await run_migrations(test_pool)
    cid, sched_id, repo = await _seed_active_doctor_1st(test_pool)

    await _drive_to_calendar(e2e_bot, cid)

    # Race: a verdict lands while the calendar is open — the chain closes.
    await repo.append(
        contact_id=cid,
        event_type=EventType.ANALYSIS_RESULT,
        payload={"previous_event_id": sched_id, "verdict": "ok"},
        created_by=_TID,
    )

    await e2e_bot.click_button(
        CalendarCallback(act=CalendarAct.day, year=2026, month=7, day=3).pack()
    )

    # No orphan ACTION_EXTENDED; the stage stays closed.
    events = await repo.get_for_contact(cid)
    assert not [e for e in events if e.event_type == EventType.ACTION_EXTENDED]
    assert compute_doctor_1st(events, now=_NOW).kind == TrackBStageKind.CLOSED_SUCCESS
    # No dead screen: the fresh main card was reposted as the newest message.
    last = e2e_bot.get_last_bot_message()
    assert last is not None and "Doctor Resched E2E" in (last.text or "")
