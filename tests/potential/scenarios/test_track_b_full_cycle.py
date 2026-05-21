"""E2E: Track B full cycles via AnalysisService -> compute_track_b.

Drives the real AnalysisService against a real CandidateEventsRepository
(test_pool) and asserts compute_track_b returns the expected state after
each transition.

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

from db.migrate import run_migrations
from potential.models.enums import CardMode, EventType, TrackStateKind
from potential.models.track_state import OtherTrackState, PeriodTrackState
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.analysis_service import AnalysisService
from potential.services.track_state.analysis import compute_track_b
from potential.services.track_state.card_mode import compute_card_mode
from potential.services.track_state.finality import compute_finality
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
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

    appt_id = await service.save_analyses_appointment(
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    submit_id = await service.mark_analysis_submitted(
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
    state = compute_track_b(events, now=date(2026, 4, 25))
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.verdict == "ok"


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

    appt_id = await service.save_analyses_appointment(
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    await service.cancel_analyses_no_show(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=appt_id,
        cancel_date=date(2026, 4, 25),
        short_ru="не отвечает",
        short_uz="javob bermayapti",
        original_lang="ru",
        normalized_by_llm=True,
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_track_b(events, now=date(2026, 4, 25))
    assert state.kind is TrackStateKind.CLOSED_NEGATIVE
    assert state.closed_reason_code == "no_show"
    assert "не отвечает" in state.closed_reason_ru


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
    appt_id = await service.save_analyses_appointment(
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    submit_id = await service.mark_analysis_submitted(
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
        short_ru="антибиотики",
        short_uz="antibiotik",
        original_lang="ru",
        normalized_by_llm=True,
        treatment_end_date=date(2026, 5, 2),
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_track_b(events, now=date(2026, 4, 25))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE

    # Prolong once.
    await service.prolong_treatment(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=treatment_id,
        short_ru="ещё неделя",
        short_uz="yana 1 hafta",
        original_lang="ru",
        normalized_by_llm=True,
        new_end_date=date(2026, 5, 9),
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_track_b(events, now=date(2026, 5, 1))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_extension_count == 1

    # Retake.
    retake_id = await service.save_analyses_appointment(
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 5, 12),
        is_retake=True,
        previous_treatment_event_id=treatment_id,
    )
    submit2_id = await service.mark_analysis_submitted(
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
    state = compute_track_b(events, now=date(2026, 5, 14))
    assert state.kind is TrackStateKind.CLOSED_SUCCESS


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

    appt_id = await service.save_analyses_appointment(
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    submit_id = await service.mark_analysis_submitted(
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
        short_ru="антибиотики",
        short_uz="antibiotik",
        original_lang="ru",
        normalized_by_llm=True,
        treatment_end_date=date(2026, 5, 2),
    )
    await service.cancel_treatment_not_treated(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=treatment_id,
        short_ru="сорвалась",
        short_uz="tushib qoldi",
        original_lang="ru",
        normalized_by_llm=False,
    )
    events = await repo.get_for_contact(contact.id)
    state = compute_track_b(events, now=date(2026, 5, 5))
    assert state.kind is TrackStateKind.CLOSED_NEGATIVE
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

    appt_id = await service.save_analyses_appointment(
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    submit_id = await service.mark_analysis_submitted(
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
        short_ru="бесплодие 2 степени",
        short_uz="bepushtlik 2-darajasi",
        original_lang="ru",
        normalized_by_llm=True,
    )
    # PM-S5-2: result MUST come before rejection.
    assert result_id < rejection_id

    events = await repo.get_for_contact(contact.id)
    track_a = PeriodTrackState()
    track_b = compute_track_b(events, now=date(2026, 4, 25))
    track_c = OtherTrackState(kind=TrackStateKind.EMPTY)
    final = compute_finality(events)
    mode = compute_card_mode(events, (track_a, track_b, track_c), final)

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

    appt_id = await service.save_analyses_appointment(
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    e1 = await service.reschedule_analyses(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=appt_id,
        new_appointment_date=date(2026, 4, 23),
    )
    e2 = await service.reschedule_analyses(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=e1,
        new_appointment_date=date(2026, 4, 24),
    )
    e3 = await service.reschedule_analyses(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=e2,
        new_appointment_date=date(2026, 4, 25),
    )
    submit_id = await service.mark_analysis_submitted(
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
    state = compute_track_b(events, now=date(2026, 4, 28))
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
