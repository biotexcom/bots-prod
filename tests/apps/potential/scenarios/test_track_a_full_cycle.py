"""E2E: Track A full cycle via PeriodService -> compute_period / compute_coke.

Drives the real PeriodService against a real CandidateEventsRepository
(test_pool) and asserts the live per-stage folds (compute_period / compute_coke)
return the expected state after each transition. Exercises:
- save_waiting_period -> WAITING
- complete_period_waiting -> STARTED (S27)
- start_coke -> COKE ACTIVE (S27)
- finish_coke -> FINISHED
- alternative: cancel_waiting_period -> CANCELLED (period_cancelled)
- alternative: stop_coke -> STOPPED (stopped_coke)
- reschedule_waiting -> WAITING with extension_count=1
"""

from __future__ import annotations

from datetime import date

import asyncpg
import pytest

from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.period_service import PeriodService
from apps.potential.services.track_state.period import compute_coke, compute_period
from db.migrate import run_migrations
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

    # 1. Save period_waiting -> WAITING
    waiting_id = await service.save_waiting_period(
        contact_id=contact.id,
        telegram_id=99,
        expected_date=date(2026, 4, 25),
    )
    events = await repo.get_for_contact(contact.id)
    period = compute_period(events, now=date(2026, 4, 18))
    assert period.kind == PeriodKind.WAITING
    assert period.expected == date(2026, 4, 25)
    assert period.waiting_event_id == waiting_id

    # 2a. Manager clicks [🟢 Начались] → STARTED (S27)
    await service.complete_period_waiting(
        contact_id=contact.id,
        telegram_id=99,
        previous_waiting_event_id=waiting_id,
        period_date=date(2026, 4, 25),
    )
    events = await repo.get_for_contact(contact.id)
    period = compute_period(events, now=date(2026, 4, 26))
    assert period.kind == PeriodKind.STARTED
    assert period.period_date == date(2026, 4, 25)

    # 2b. Manager clicks [💊 Коки] → calendar → start_coke → COKE ACTIVE
    past_start = date(2024, 1, 1)
    await service.start_coke(
        contact_id=contact.id,
        telegram_id=99,
        start_date=past_start,
    )
    events = await repo.get_for_contact(contact.id)
    coke = compute_coke(events, now=date(2026, 5, 1))
    assert coke.kind == CokeKind.ACTIVE
    assert coke.coke_start == past_start

    # 3. Trainee clicks [✅ Закончила курс]
    assert coke.coke_event_id is not None
    await service.finish_coke(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=coke.coke_event_id,
        end_date=date(2026, 5, 15),
    )
    events = await repo.get_for_contact(contact.id)
    coke_final = compute_coke(events, now=date(2026, 5, 16))
    assert coke_final.kind == CokeKind.FINISHED
    assert coke_final.coke_total_days > 0  # closed_at - 2024-01-01 is years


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
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="ошибка цикла",
        full_uz="siklda xato",
    )
    events = await repo.get_for_contact(contact.id)
    period = compute_period(events, now=date(2026, 4, 27))
    assert period.kind == PeriodKind.CANCELLED
    assert period.closed_reason_code == "period_cancelled"
    assert period.closed_reason_ru == "ошибка цикла"
    assert period.closed_reason_uz == "siklda xato"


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
        full_ru="побочки, тошнота",
        full_uz="yon ta'sirlar",
    )
    events = await repo.get_for_contact(contact.id)
    coke = compute_coke(events, now=date(2026, 4, 30))
    assert coke.kind == CokeKind.STOPPED
    assert coke.closed_reason_code == "stopped_coke"
    assert coke.closed_reason_ru == "побочки, тошнота"
    assert coke.coke_total_days > 0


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
    period = compute_period(events, now=date(2026, 4, 27))
    assert period.kind == PeriodKind.WAITING
    assert period.expected == date(2026, 4, 28)
    assert period.extension_count == 1
    assert period.waiting_event_id == waiting_id  # chain anchor preserved
