"""E2E: Surrogate+donor verdict cycles via AnalysisService -> compute_track_b.

Drives the real AnalysisService against a real CandidateEventsRepository
(test_pool) and asserts compute_track_b returns the expected state after
each transition.

3 cycles cover:
1. analyses → submitted → 1st ok → donor ok → CLOSED_SUCCESS (full path)
2. analyses → submitted → 1st ok → donor rejected → CLOSED_SUCCESS (downgrade)
3. treatment → retake → 1st ok → donor ok (treatment-then-donor full path)
"""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import asyncpg
import pytest

from db.migrate import run_migrations
from potential.models.enums import TrackStateKind
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.analysis_service import AnalysisService
from potential.services.track_state.analysis import compute_track_b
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
    ok_event_id = await service.record_verdict_ok(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=submit_id,
    )

    events_mid = await repo.get_for_contact(contact.id)
    state_mid = compute_track_b(
        events_mid,
        now=date(2026, 5, 17),
        program_type="surrogate_donor",
    )
    assert state_mid.kind is TrackStateKind.CLOSED_SUCCESS

    await service.save_doctor_2nd_appointment(
        contact_id=contact.id,
        telegram_id=99,
        scheduled_date=date(2026, 5, 20),
    )

    events = await repo.get_for_contact(contact.id)
    state = compute_track_b(
        events,
        now=date(2026, 5, 17),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.WAITING_DONOR_VERDICT
    assert state.substage == "donor_2nd_waiting"

    await service.record_donor_verdict(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=ok_event_id,
        verdict="ok",
        donor_expected_at=date(2026, 5, 22),
    )

    events2 = await repo.get_for_contact(contact.id)
    state2 = compute_track_b(
        events2,
        now=date(2026, 5, 25),
        program_type="surrogate_donor",
    )
    assert state2.kind is TrackStateKind.CLOSED_SUCCESS
    assert state2.substage == "doctor_2nd"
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
    ok_event_id = await service.record_verdict_ok(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=submit_id,
    )

    await service.record_donor_verdict(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=ok_event_id,
        verdict="rejected",
        donor_expected_at=date(2026, 5, 22),
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="АМГ ниже нормы для донорства",
        full_uz="AMG donorlik uchun normadan past",
    )

    events2 = await repo.get_for_contact(contact.id)
    state2 = compute_track_b(
        events2,
        now=date(2026, 5, 25),
        program_type="surrogate_donor",
    )
    assert state2.kind is TrackStateKind.CLOSED_SUCCESS
    assert state2.substage == "doctor_2nd"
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
    ok_event_id = await service.record_verdict_ok(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=submit2_id,
    )

    events_mid2 = await repo.get_for_contact(contact.id)
    state_mid2 = compute_track_b(
        events_mid2,
        now=date(2026, 5, 12),
        program_type="surrogate_donor",
    )
    assert state_mid2.kind is TrackStateKind.CLOSED_SUCCESS

    await service.save_doctor_2nd_appointment(
        contact_id=contact.id,
        telegram_id=99,
        scheduled_date=date(2026, 5, 18),
    )

    events = await repo.get_for_contact(contact.id)
    state = compute_track_b(
        events,
        now=date(2026, 5, 12),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.WAITING_DONOR_VERDICT

    await service.record_donor_verdict(
        contact_id=contact.id,
        telegram_id=99,
        previous_event_id=ok_event_id,
        verdict="ok",
        donor_expected_at=date(2026, 5, 22),
    )

    events2 = await repo.get_for_contact(contact.id)
    state2 = compute_track_b(
        events2,
        now=date(2026, 5, 25),
        program_type="surrogate_donor",
    )
    assert state2.kind is TrackStateKind.CLOSED_SUCCESS
    assert state2.substage == "doctor_2nd"
    assert state2.verdict == "ok"
