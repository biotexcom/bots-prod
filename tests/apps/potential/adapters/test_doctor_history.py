"""ф5 §4.5: the doctor brain's FACTS come from the potential side — the
DOCTOR-scope history plus the donor age-gate line (age math lives here; the
doctor conduit never imports apps/potential)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from unittest.mock import AsyncMock

from apps.potential.adapters.doctor_history import AdvisorCaseHistoryReader
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.program_age_block import AgeSource, ProgramAgeBlock
from apps.potential.services.track_state.verdict_plan import (
    PlanStep,
    VerdictPlanState,
)

_CTX = "HISTORY:\n2026-07-10 — analyses collected\nCURRENT STATE:\nanalyses: done"


def _block(
    *,
    age: int | None = 24,
    full_stop: bool = False,
    donor_blocked_by: Literal["age", "doctor"] | None = None,
) -> ProgramAgeBlock:
    return ProgramAgeBlock(
        age=age,
        source=AgeSource.PASSPORT,
        full_stop=full_stop,
        soft_age_warning=False,
        donor_blocked_by=donor_blocked_by,
        dif_blocked_by_program=False,
    )


def _reader(
    block: ProgramAgeBlock | None,
    *,
    plan: VerdictPlanState | None = None,
    events: list[object] | None = None,
) -> AdvisorCaseHistoryReader:
    builder = AsyncMock()
    builder.build_advisor_context.return_value = _CTX
    fetcher = AsyncMock()
    card = AsyncMock()
    card.age_block = block
    card.verdict_plan = plan or VerdictPlanState()
    card.events = list(events or [])
    fetcher.fetch_card.return_value = card
    return AdvisorCaseHistoryReader(builder, fetcher)


async def test_history_is_the_advisor_blocks_history_half() -> None:
    facts = await _reader(_block()).case_brain_facts(7)
    assert facts.history == "HISTORY:\n2026-07-10 — analyses collected"


async def test_open_donor_gate_line() -> None:
    facts = await _reader(_block(age=24)).case_brain_facts(7)
    assert facts.donor_age_gate_open is True
    assert facts.age_line_ru == "донор по возрасту: открыт (24)"
    assert facts.plan_remaining_ru == ()  # no plan → empty


async def test_remaining_plan_steps_cross_the_boundary() -> None:
    # ф6 T14: the card's not-yet-done doctor-plan steps arrive tagged 🧪/🤒.
    plan = VerdictPlanState(
        steps=(
            PlanStep(
                order=1, step="analyses", text_ru="сдать кровь", text_uz="",
                closing=False, doctor="doctor_1st", verdict_event_id=3,
                started=False, done=False,
            ),
            PlanStep(
                order=2, step="treatment", text_ru="пропить железо", text_uz="",
                closing=False, doctor="doctor_1st", verdict_event_id=3,
                started=False, done=False,
            ),
        )
    )
    facts = await _reader(_block(), plan=plan).case_brain_facts(7)
    assert facts.plan_remaining_ru == ("🧪 сдать кровь", "🤒 пропить железо")


async def test_donor_blocked_by_age_closes_the_gate() -> None:
    facts = await _reader(_block(age=33, donor_blocked_by="age")).case_brain_facts(7)
    assert facts.donor_age_gate_open is False
    assert facts.age_line_ru == "донор по возрасту: закрыт (33)"


async def test_full_stop_closes_the_gate() -> None:
    facts = await _reader(_block(age=41, full_stop=True)).case_brain_facts(7)
    assert facts.donor_age_gate_open is False
    assert facts.age_line_ru == "донор по возрасту: закрыт (41)"


async def test_missing_age_block_is_a_closed_gate_with_an_honest_line() -> None:
    facts = await _reader(None).case_brain_facts(7)
    assert facts.donor_age_gate_open is False
    assert facts.age_line_ru == "донор по возрасту: закрыт (возраст неизвестен)"


def _dm_event(
    ev_id: int, direction: str, payload_extra: dict[str, Any] | None = None
) -> CandidateEvent:
    payload: dict[str, Any] = {
        "direction": direction, "section": "doctor", "text_ru": "Вопрос?",
    }
    payload.update(payload_extra or {})
    return CandidateEvent(
        id=ev_id,
        contact_id=7,
        event_type=EventType.DOCTOR_MESSAGE,
        payload=payload,
        created_at=datetime(2026, 7, 16, tzinfo=UTC),
        created_by=1,
    )


async def test_case_brain_facts_open_questions_pairing() -> None:
    # f7 Clarify 2: a delivered manager question is OPEN until a later doctor
    # message carries answers_topic_message_id == its topic_message_id.
    open_q = _dm_event(10, "manager", {"topic_message_id": 500})
    answered_q = _dm_event(11, "manager", {"topic_message_id": 501})
    answer = _dm_event(12, "doctor", {"answers_topic_message_id": 501})
    facts = await _reader(
        _block(), events=[open_q, answered_q, answer]
    ).case_brain_facts(7)
    assert facts.open_questions_ru == ("[m10] Вопрос?",)


async def test_open_questions_empty_without_manager_messages() -> None:
    facts = await _reader(_block()).case_brain_facts(7)
    assert facts.open_questions_ru == ()
