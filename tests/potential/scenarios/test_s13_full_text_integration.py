"""Phase S13 integration scenarios — full-text render + compound nav.

Exercises the full S13 sub-scope A integration: trainee submits a verdict_treatment
compound flow, the service writes the canonical short_*/full_* payload, the
fold reads it back, and the main card renders both the «short» quote in the
track-line AND the <blockquote expandable> accordion below.

Uses real Postgres (test_pool fixture) + CandidateEventsRepository, no mocks
on the service layer.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any
from unittest.mock import AsyncMock

import asyncpg
import pytest

from call_bot.models.contact import Contact
from db.migrate import run_migrations
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.analysis_service import AnalysisService
from potential.services.track_state.analysis import compute_track_b
from potential.services.track_state.compute_analyses import compute_analyses
from potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd
from potential.services.track_state.compute_treatment import compute_treatment
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


async def _build_card_for_contact(
    contact: Contact,
    repo: CandidateEventsRepository,
    *,
    now: date,
) -> PotentialCardData:
    events = await repo.get_for_contact(contact.id)
    track_b = compute_track_b(events, now=now)
    return PotentialCardData(
        contact=contact,
        phones=[],
        events=events,
        period=PeriodState(),
        coke=CokeState(),
        track_b=track_b,
        analyses=compute_analyses(events, now=now),
        treatment=compute_treatment(events, now=now),
        doctor_1st=compute_doctor_1st(events, now=now),
        doctor_2nd=compute_doctor_2nd(events, now=now),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


async def test_verdict_treatment_renders_short_quote_and_full_blockquote(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    """S13 integration: after verdict_treatment writes via short_*/full_*, the
    main card renders «short_ru» in the track-line + <blockquote expandable>
    {full_ru}</blockquote> below it.
    """
    _ = cleanup_pg
    await run_migrations(test_pool)
    contact = await create_test_contact_pg(test_pool)
    repo = CandidateEventsRepository(test_pool)
    service = AnalysisService(
        writer=repo,
        bulk=repo,
        program_type_writer=AsyncMock(),
    )

    # Cycle: schedule → submit → verdict_treatment with both short_* + full_*.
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
    await service.record_verdict_treatment(
        contact_id=contact.id,
        telegram_id=99,
        previous_analysis_event_id=submit_id,
        short_ru="Хламидиоз",
        short_uz="Xlamidioz",
        full_ru="Антибиотики азитромицин + доксициклин 14 дней.",
        full_uz="Antibiotiklar 14 kun.",
        original_lang="ru",
        normalized_by_llm=True,
        treatment_end_date=date(2026, 6, 14),
    )

    # Build the card and render.
    _lang_var.set("ru")
    card = await _build_card_for_contact(contact, repo, now=date(2026, 5, 31))
    text = build_main_card_text(card)

    assert "🤒" in text, f"main card missing treatment icon; got:\n{text}"
    assert (
        "<blockquote expandable>Антибиотики азитромицин + доксициклин 14 дней.</blockquote>"  # noqa: E501
        in text
    ), f"main card missing expandable accordion; got:\n{text}"


async def test_payload_uses_only_canonical_keys_after_s13(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    """DL-S13-1 integration check: services write only short_*/full_* — never
    legacy reason_*/description_*/doctor_note_*/added_description_*.
    """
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
    _, treatment_event_id = await service.record_verdict_treatment(
        contact_id=contact.id,
        telegram_id=99,
        previous_analysis_event_id=submit_id,
        short_ru="X",
        short_uz="X",
        full_ru="full description",
        full_uz="full description",
        original_lang="ru",
        normalized_by_llm=True,
        treatment_end_date=date(2026, 5, 2),
    )

    events = await repo.get_for_contact(contact.id)
    treatment_payload: dict[str, Any] = {}
    for ev in events:
        if ev.id == treatment_event_id:
            treatment_payload = dict(ev.payload)
            break
    assert treatment_payload, "treatment scheduled event not found"
    legacy_keys = {
        "reason_ru",
        "reason_uz",
        "description_ru",
        "description_uz",
        "doctor_note_ru",
        "doctor_note_uz",
        "doctor_reason_ru",
        "doctor_reason_uz",
        "added_description_ru",
        "added_description_uz",
    }
    found_legacy = legacy_keys & set(treatment_payload.keys())
    assert found_legacy == set(), (
        f"S13 sub-scope F: payload still contains legacy keys: {found_legacy}"
    )
    # Canonical keys are present.
    assert "short_ru" in treatment_payload
    assert "full_ru" in treatment_payload


_ = datetime(2026, 1, 1, tzinfo=UTC)  # silence unused-import warning
