"""E2E: Track A full cycle via PeriodService -> compute_track_a.

Drives the real PeriodService against a real CandidateEventsRepository
(test_pool) and asserts compute_track_a returns the expected state after
each transition. Exercises:
- save_waiting_period -> WAITING_PERIOD
- complete_period_waiting -> WAITING_COKE (S27)
- start_coke -> COKE_ACTIVE (S27)
- finish_coke -> CLOSED_SUCCESS
- alternative: cancel_waiting_period -> CLOSED_NEGATIVE (period_cancelled)
- alternative: stop_coke -> CLOSED_NEGATIVE (stopped_coke)
- reschedule_waiting -> WAITING_PERIOD with extension_count=1
"""

from __future__ import annotations

from datetime import date

import asyncpg
import pytest

from db.migrate import run_migrations
from potential.models.enums import TrackStateKind
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.period_service import PeriodService
from potential.services.track_state.period import compute_track_a
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_full_cycle_waiting_to_coke_to_finished(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    _ = cleanup_pg
    await run_migrations(test_pool)
    contact = await create_test_contact_pg(test_pool)
    repo = CandidateEventsRepository(test_pool)
    service = PeriodService(writer=repo, bulk=repo)

    # 1. Save period_waiting -> WAITING_PERIOD
    waiting_id = await service.save_waiting_period(
        contact_id=contact.id,
        telegram_id=99,
        expected_date=date(2026, 4, 25),
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_track_a(events, now=date(2026, 4, 18))
    assert state.kind == TrackStateKind.WAITING_PERIOD
    assert state.expected == date(2026, 4, 25)
    assert state.waiting_event_id == waiting_id

    # 2a. Manager clicks [🟢 Начались] → WAITING_COKE (S27)
    await service.complete_period_waiting(
        contact_id=contact.id,
        telegram_id=99,
        previous_waiting_event_id=waiting_id,
        period_date=date(2026, 4, 25),
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_track_a(events, now=date(2026, 4, 26))
    assert state.kind == TrackStateKind.WAITING_COKE
    assert state.period_date == date(2026, 4, 25)

    # 2b. Manager clicks [💊 Коки] → calendar → start_coke → COKE_ACTIVE
    past_start = date(2024, 1, 1)
    await service.start_coke(
        contact_id=contact.id,
        telegram_id=99,
        start_date=past_start,
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_track_a(events, now=date(2026, 5, 1))
    assert state.kind == TrackStateKind.COKE_ACTIVE
    assert state.coke_start == past_start

    # 3. Trainee clicks [✅ Закончила курс]
    assert state.coke_event_id is not None
    await service.finish_coke(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=state.coke_event_id,
        end_date=date(2026, 5, 15),
    )
    events = await repo.get_for_contact(contact.id)
    final_state = compute_track_a(events, now=date(2026, 5, 16))
    assert final_state.kind == TrackStateKind.CLOSED_SUCCESS
    assert final_state.coke_total_days > 0  # closed_at - 2024-01-01 is years


async def test_cancel_waiting_persists_bilingual_reason(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    _ = cleanup_pg
    await run_migrations(test_pool)
    contact = await create_test_contact_pg(test_pool)
    repo = CandidateEventsRepository(test_pool)
    service = PeriodService(writer=repo, bulk=repo)

    waiting_id = await service.save_waiting_period(
        contact_id=contact.id,
        telegram_id=99,
        expected_date=date(2026, 4, 25),
    )
    await service.cancel_waiting_period(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=waiting_id,
        short_ru="ошибка цикла",
        short_uz="siklda xato",
        original_lang="ru",
        normalized_by_llm=True,
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_track_a(events, now=date(2026, 4, 27))
    assert state.kind == TrackStateKind.CLOSED_NEGATIVE
    assert state.closed_reason_code == "period_cancelled"
    assert state.closed_reason_ru == "ошибка цикла"
    assert state.closed_reason_uz == "siklda xato"


async def test_stop_coke_persists_days_and_reason(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    _ = cleanup_pg
    await run_migrations(test_pool)
    contact = await create_test_contact_pg(test_pool)
    repo = CandidateEventsRepository(test_pool)
    service = PeriodService(writer=repo, bulk=repo)

    waiting_id = await service.save_waiting_period(
        contact_id=contact.id,
        telegram_id=99,
        expected_date=date(2026, 4, 25),
    )
    await service.complete_period_waiting(
        contact_id=contact.id,
        telegram_id=99,
        previous_waiting_event_id=waiting_id,
        period_date=date(2026, 4, 25),
    )
    coke_id = await service.start_coke(
        contact_id=contact.id,
        telegram_id=99,
        start_date=date(2024, 1, 1),
    )
    await service.stop_coke(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=coke_id,
        stop_date=date(2026, 4, 30),
        short_ru="побочки, тошнота",
        short_uz="yon ta'sirlar",
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_track_a(events, now=date(2026, 4, 30))
    assert state.kind == TrackStateKind.CLOSED_NEGATIVE
    assert state.closed_reason_code == "stopped_coke"
    assert state.closed_reason_ru == "побочки, тошнота"
    assert state.coke_total_days > 0


async def test_reschedule_grows_extension_count(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    _ = cleanup_pg
    await run_migrations(test_pool)
    contact = await create_test_contact_pg(test_pool)
    repo = CandidateEventsRepository(test_pool)
    service = PeriodService(writer=repo, bulk=repo)

    waiting_id = await service.save_waiting_period(
        contact_id=contact.id,
        telegram_id=99,
        expected_date=date(2026, 4, 25),
    )
    await service.reschedule_waiting(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=waiting_id,
        new_expected_date=date(2026, 4, 28),
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_track_a(events, now=date(2026, 4, 27))
    assert state.kind == TrackStateKind.WAITING_PERIOD
    assert state.expected == date(2026, 4, 28)
    assert state.extension_count == 1
    assert state.waiting_event_id == waiting_id  # chain anchor preserved
