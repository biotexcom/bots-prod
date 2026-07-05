"""Event-seeding helpers for the legacy analyses stage (1d Task 21 / D5b).

The manual-flow WRITERS (`save_analyses_appointment` / `mark_analysis_
submitted` / `cancel_analyses_no_show`) died with D5b, but the FOLD keeps
reading their events forever (read-compat, §D-5.12) — these helpers write the
exact legacy payload shapes so the downstream scenarios (verdicts, treatment,
card modes, full-text rendering) keep exercising real history."""

from __future__ import annotations

from datetime import date

from apps.potential.models.enums import EventType
from apps.potential.repositories.candidate_events_repo import (
    CandidateEventsRepository,
)


async def seed_analyses_appointment(
    repo: CandidateEventsRepository,
    *,
    contact_id: int,
    telegram_id: int,
    appointment_date: date,
    is_retake: bool = False,
    previous_treatment_event_id: int | None = None,
) -> int:
    payload: dict[str, object] = {
        "kind": "analysis",
        "appointment_date": appointment_date.isoformat(),
        "is_retake": is_retake,
    }
    if previous_treatment_event_id is not None:
        payload["previous_treatment_event_id"] = previous_treatment_event_id
    return await repo.append(
        contact_id=contact_id,
        event_type=EventType.ACTION_SCHEDULED,
        payload=payload,
        created_by=telegram_id,
    )


async def seed_analysis_submitted(
    repo: CandidateEventsRepository,
    *,
    contact_id: int,
    telegram_id: int,
    previous_event_id: int,
    submitted_at: date,
    result_date: date | None = None,
) -> int:
    payload: dict[str, object] = {
        "previous_event_id": previous_event_id,
        "submitted_at": submitted_at.isoformat(),
    }
    if result_date is not None:
        payload["result_date"] = result_date.isoformat()
    return await repo.append(
        contact_id=contact_id,
        event_type=EventType.ANALYSIS_SUBMITTED,
        payload=payload,
        created_by=telegram_id,
    )


async def seed_analyses_no_show(
    repo: CandidateEventsRepository,
    *,
    contact_id: int,
    telegram_id: int,
    previous_event_id: int,
    cancel_date: date,
    original_lang: str = "ru",
    normalized_by_llm: bool = False,
    full_ru: str = "",
    full_uz: str = "",
) -> int:
    return await repo.append(
        contact_id=contact_id,
        event_type=EventType.ACTION_CANCELLED,
        payload={
            "kind": "analysis",
            "reason_code": "no_show",
            "previous_event_id": previous_event_id,
            "cancel_date": cancel_date.isoformat(),
            "original_lang": original_lang,
            "normalized_by_llm": normalized_by_llm,
            "full_ru": full_ru,
            "full_uz": full_uz,
        },
        created_by=telegram_id,
    )


async def seed_analyses_reschedule(
    repo: CandidateEventsRepository,
    *,
    contact_id: int,
    telegram_id: int,
    previous_event_id: int,
    new_appointment_date: date,
    full_ru: str = "",
    full_uz: str = "",
) -> int:
    return await repo.append(
        contact_id=contact_id,
        event_type=EventType.ACTION_EXTENDED,
        payload={
            "kind": "analysis",
            "previous_event_id": previous_event_id,
            "new_appointment_date": new_appointment_date.isoformat(),
            "full_ru": full_ru,
            "full_uz": full_uz,
        },
        created_by=telegram_id,
    )
