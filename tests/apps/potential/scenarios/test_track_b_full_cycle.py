"""E2E: Track B full cycles via AnalysisService -> per-stage compute_*.

Drives the real AnalysisService against a real CandidateEventsRepository
(test_pool) and asserts the per-stage track-B state (compute_analyses /
compute_treatment) returns the expected state after each transition.

6 cycles cover:
1. analyses_appointed -> submitted -> verdict_ok -> CLOSED_SUCCESS
2. analyses_appointed -> no_show (cancel) -> CLOSED_NEGATIVE
3. analyses -> submitted -> treatment_needed -> prolong -> retake -> ok
4. analyses -> submitted -> treatment_needed -> cancel not_treated
5. analyses -> submitted -> verdict_rejected -> compute_card_mode = REJECTED
6. analyses_reschedule_chain (3 reschedules) -> submitted -> verdict_ok
"""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import asyncpg
import pytest

from apps.potential.models.enums import (
    CardMode,
    EventType,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.track_state import CokeState, OtherTrackState, PeriodState
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.analysis_service import AnalysisService
from apps.potential.services.track_state.card_mode import compute_card_mode
from apps.potential.services.track_state.compute_analyses import compute_analyses
from apps.potential.services.track_state.compute_treatment import compute_treatment
from apps.potential.services.track_state.finality import compute_finality
from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg
from tests.apps.potential.scenarios.analyses_seed import (
    seed_analyses_appointment,
    seed_analysis_submitted,
    seed_analyses_no_show,
    seed_analyses_reschedule,
)

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_analyses_cycle_appointed_submitted_ok(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    _ = cleanup_pg
    await run_migrations(test_pool)
    contact = await create_test_contact_pg(test_pool)
    repo = CandidateEventsRepository(test_pool)
    service = AnalysisService(
        writer=repo,
        bulk=repo,
        program_type_writer=AsyncMock(),
    )

    appt_id = await seed_analyses_appointment(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    submit_id = await seed_analysis_submitted(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=appt_id,
        submitted_at=date(2026, 4, 22),
        result_date=date(2026, 4, 29),
    )
    await service.record_verdict_ok(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=submit_id,
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_analyses(events, now=date(2026, 4, 25))
    assert state.kind is TrackBStageKind.CLOSED_SUCCESS


async def test_analyses_cycle_no_show(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    _ = cleanup_pg
    await run_migrations(test_pool)
    contact = await create_test_contact_pg(test_pool)
    repo = CandidateEventsRepository(test_pool)
    service = AnalysisService(
        writer=repo,
        bulk=repo,
        program_type_writer=AsyncMock(),
    )

    appt_id = await seed_analyses_appointment(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    await seed_analyses_no_show(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=appt_id,
        cancel_date=date(2026, 4, 25),
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="не отвечает на звонки",
        full_uz="qo'ng'iroqlarga javob bermayapti",
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_analyses(events, now=date(2026, 4, 25))
    assert state.kind is TrackBStageKind.CLOSED_NEGATIVE
    assert state.closed_reason_code == "no_show"
    assert "не отвечает" in state.full_ru


async def test_analyses_cycle_treatment_retake_ok(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    _ = cleanup_pg
    await run_migrations(test_pool)
    contact = await create_test_contact_pg(test_pool)
    repo = CandidateEventsRepository(test_pool)
    service = AnalysisService(
        writer=repo,
        bulk=repo,
        program_type_writer=AsyncMock(),
    )

    # Cycle 1: schedule -> submit -> verdict_treatment.
    appt_id = await seed_analyses_appointment(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    submit_id = await seed_analysis_submitted(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=appt_id,
        submitted_at=date(2026, 4, 22),
        result_date=date(2026, 4, 29),
    )
    _, treatment_id = await service.record_verdict_treatment(
        contact_id=contact.id,
        telegram_id=99,
        previous_analysis_event_id=submit_id,
        original_lang="ru",
        normalized_by_llm=True,
        treatment_end_date=date(2026, 5, 2),
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_treatment(events, now=date(2026, 4, 25))
    assert state.kind is TrackBStageKind.ACTIVE

    # Prolong once.
    await service.prolong_treatment(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=treatment_id,
        original_lang="ru",
        normalized_by_llm=True,
        new_end_date=date(2026, 5, 9),
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_treatment(events, now=date(2026, 5, 1))
    assert state.kind is TrackBStageKind.ACTIVE
    assert state.extension_count == 1

    # Retake.
    retake_id = await seed_analyses_appointment(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 5, 12),
        is_retake=True,
        previous_treatment_event_id=treatment_id,
    )
    submit2_id = await seed_analysis_submitted(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=retake_id,
        submitted_at=date(2026, 5, 12),
        result_date=date(2026, 5, 19),
    )
    await service.record_verdict_ok(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=submit2_id,
    )
    events = await repo.get_for_contact(contact.id)
    analyses_state = compute_analyses(events, now=date(2026, 5, 14))
    assert analyses_state.kind is TrackBStageKind.CLOSED_SUCCESS


async def test_analyses_cycle_treatment_cancel_not_treated(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    _ = cleanup_pg
    await run_migrations(test_pool)
    contact = await create_test_contact_pg(test_pool)
    repo = CandidateEventsRepository(test_pool)
    service = AnalysisService(
        writer=repo,
        bulk=repo,
        program_type_writer=AsyncMock(),
    )

    appt_id = await seed_analyses_appointment(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    submit_id = await seed_analysis_submitted(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=appt_id,
        submitted_at=date(2026, 4, 22),
        result_date=date(2026, 4, 29),
    )
    _, treatment_id = await service.record_verdict_treatment(
        contact_id=contact.id,
        telegram_id=99,
        previous_analysis_event_id=submit_id,
        original_lang="ru",
        normalized_by_llm=True,
        treatment_end_date=date(2026, 5, 2),
    )
    await service.cancel_treatment_not_treated(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=treatment_id,
        cancel_date=date(2026, 5, 1),
        original_lang="ru",
        normalized_by_llm=False,
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_treatment(events, now=date(2026, 5, 5))
    assert state.kind is TrackBStageKind.CLOSED_NEGATIVE
    assert state.closed_reason_code == "not_treated"


async def test_analyses_cycle_rejected_flips_card_mode(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    """PM-S5-2: 2-event txn lands in correct order; card mode flips to REJECTED."""
    _ = cleanup_pg
    await run_migrations(test_pool)
    contact = await create_test_contact_pg(test_pool)
    repo = CandidateEventsRepository(test_pool)
    service = AnalysisService(
        writer=repo,
        bulk=repo,
        program_type_writer=AsyncMock(),
    )

    appt_id = await seed_analyses_appointment(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    submit_id = await seed_analysis_submitted(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=appt_id,
        submitted_at=date(2026, 4, 22),
        result_date=date(2026, 4, 29),
    )
    result_id, rejection_id = await service.record_verdict_rejected(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=submit_id,
        original_lang="ru",
        normalized_by_llm=True,
    )
    # PM-S5-2: result MUST come before rejection.
    assert result_id < rejection_id

    events = await repo.get_for_contact(contact.id)
    track_c = OtherTrackState(kind=TrackStateKind.EMPTY)
    final = compute_finality(events)
    mode = compute_card_mode(events, (PeriodState(), CokeState(), track_c), final)

    assert mode is CardMode.REJECTED
    # Verify CONTACT_REJECTED actually landed.
    assert any(e.event_type == EventType.CONTACT_REJECTED for e in events)


async def test_analyses_reschedule_chain(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    _ = cleanup_pg
    await run_migrations(test_pool)
    contact = await create_test_contact_pg(test_pool)
    repo = CandidateEventsRepository(test_pool)
    service = AnalysisService(
        writer=repo,
        bulk=repo,
        program_type_writer=AsyncMock(),
    )

    appt_id = await seed_analyses_appointment(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    e1 = await seed_analyses_reschedule(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=appt_id,
        new_appointment_date=date(2026, 4, 23),
    )
    e2 = await seed_analyses_reschedule(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=e1,
        new_appointment_date=date(2026, 4, 24),
    )
    e3 = await seed_analyses_reschedule(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=e2,
        new_appointment_date=date(2026, 4, 25),
    )
    submit_id = await seed_analysis_submitted(
        repo,
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=e3,
        submitted_at=date(2026, 4, 25),
        result_date=date(2026, 5, 2),
    )
    await service.record_verdict_ok(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=submit_id,
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_analyses(events, now=date(2026, 4, 28))
    assert state.kind is TrackBStageKind.CLOSED_SUCCESS
