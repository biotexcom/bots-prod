"""E2E: Surrogate+donor verdict cycles via AnalysisService -> per-stage compute_*.

Drives the real AnalysisService against a real CandidateEventsRepository
(test_pool) and asserts the per-stage track-B state (compute_analyses for the
analysis stage, compute_doctor_2nd for the donor stage) after each transition.

3 cycles cover:
1. analyses → submitted → 1st ok → donor ok → doctor_2nd CLOSED_SUCCESS (full path)
2. analyses → submitted → 1st ok → donor rejected → doctor_2nd CLOSED_NEGATIVE
3. treatment → retake → 1st ok → donor ok (treatment-then-donor full path)
"""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import asyncpg
import pytest

from db.migrate import run_migrations
from potential.models.enums import TrackBStageKind
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.analysis_service import AnalysisService
from potential.services.track_state.compute_analyses import compute_analyses
from potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_surrogate_donor_full_path_ok(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    """Full sur+donor happy path: 1st ok → DatePicker → 2nd ok → CLOSED_SUCCESS."""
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
        appointment_date=date(2026, 5, 10),
        is_retake=False,
    )
    submit_id = await service.mark_analysis_submitted(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=appt_id,
        submitted_at=date(2026, 5, 10),
        result_date=date(2026, 5, 15),
    )
    await service.record_verdict_ok(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=submit_id,
    )

    events_mid = await repo.get_for_contact(contact.id)
    analyses_mid = compute_analyses(events_mid, now=date(2026, 5, 17))
    assert analyses_mid.kind is TrackBStageKind.CLOSED_SUCCESS

    sched_id = await service.save_doctor_2nd_appointment(
        contact_id=contact.id,
        telegram_id=99,
        scheduled_date=date(2026, 5, 20),
    )

    events = await repo.get_for_contact(contact.id)
    state = compute_doctor_2nd(
        events,
        now=date(2026, 5, 17),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackBStageKind.ACTIVE
    assert state.scheduled_date == date(2026, 5, 20)

    await service.record_donor_verdict(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=sched_id,
        verdict="ok",
        donor_expected_at=date(2026, 5, 22),
    )

    events2 = await repo.get_for_contact(contact.id)
    state2 = compute_doctor_2nd(
        events2,
        now=date(2026, 5, 25),
        program_type="surrogate_donor",
    )
    assert state2.kind is TrackBStageKind.CLOSED_SUCCESS
    assert state2.verdict == "ok"


async def test_surrogate_donor_rejection_downgrade(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    """Sur+donor: 1st ok → 2nd rejected → CLOSED_SUCCESS (effective downgrade)."""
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
        appointment_date=date(2026, 5, 10),
        is_retake=False,
    )
    submit_id = await service.mark_analysis_submitted(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=appt_id,
        submitted_at=date(2026, 5, 10),
        result_date=date(2026, 5, 15),
    )
    await service.record_verdict_ok(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=submit_id,
    )

    sched_id = await service.save_doctor_2nd_appointment(
        contact_id=contact.id,
        telegram_id=99,
        scheduled_date=date(2026, 5, 20),
    )

    await service.record_donor_verdict(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=sched_id,
        verdict="rejected",
        donor_expected_at=date(2026, 5, 22),
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="АМГ ниже нормы для донорства",
        full_uz="AMG donorlik uchun normadan past",
    )

    events2 = await repo.get_for_contact(contact.id)
    state2 = compute_doctor_2nd(
        events2,
        now=date(2026, 5, 25),
        program_type="surrogate_donor",
    )
    assert state2.kind is TrackBStageKind.CLOSED_NEGATIVE
    assert state2.verdict == "rejected"
    assert state2.donor_full_ru == "АМГ ниже нормы для донорства"
    assert state2.donor_full_uz == "AMG donorlik uchun normadan past"


async def test_treatment_then_donor_verdict_full_path(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    """Treatment loop → retake → 1st ok → 2nd ok → full success."""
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
        appointment_date=date(2026, 4, 10),
        is_retake=False,
    )
    submit_id = await service.mark_analysis_submitted(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=appt_id,
        submitted_at=date(2026, 4, 10),
        result_date=date(2026, 4, 15),
    )
    _result_eid, treatment_eid = await service.record_verdict_treatment(
        contact_id=contact.id,
        telegram_id=99,
        previous_analysis_event_id=submit_id,
        original_lang="ru",
        normalized_by_llm=False,
        treatment_end_date=date(2026, 4, 30),
        full_ru="Лечение",
        full_uz="Davolanish",
    )

    retake_id = await service.save_analyses_appointment(
        contact_id=contact.id,
        telegram_id=99,
        appointment_date=date(2026, 5, 5),
        is_retake=True,
        previous_treatment_event_id=treatment_eid,
    )
    submit2_id = await service.mark_analysis_submitted(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=retake_id,
        submitted_at=date(2026, 5, 5),
        result_date=date(2026, 5, 10),
    )
    await service.record_verdict_ok(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=submit2_id,
    )

    events_mid2 = await repo.get_for_contact(contact.id)
    analyses_mid2 = compute_analyses(events_mid2, now=date(2026, 5, 12))
    assert analyses_mid2.kind is TrackBStageKind.CLOSED_SUCCESS

    sched_id = await service.save_doctor_2nd_appointment(
        contact_id=contact.id,
        telegram_id=99,
        scheduled_date=date(2026, 5, 18),
    )

    events = await repo.get_for_contact(contact.id)
    state = compute_doctor_2nd(
        events,
        now=date(2026, 5, 12),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackBStageKind.ACTIVE

    await service.record_donor_verdict(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=sched_id,
        verdict="ok",
        donor_expected_at=date(2026, 5, 22),
    )

    events2 = await repo.get_for_contact(contact.id)
    state2 = compute_doctor_2nd(
        events2,
        now=date(2026, 5, 25),
        program_type="surrogate_donor",
    )
    assert state2.kind is TrackBStageKind.CLOSED_SUCCESS
    assert state2.verdict == "ok"
