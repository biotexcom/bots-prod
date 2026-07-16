"""ф5 §4.9 (K-1 sweep): DOCTOR_VERDICT renders in the advisor HISTORY and
passes the DOCTOR scope filter — no reader may fall back to the generic line."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

from apps.call_bot.models.contact import Contact
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import EventType
from apps.potential.models.track_state import CokeState, OtherTrackState, PeriodState
from apps.potential.services.advisor_context import (
    AdvisorContextBuilder,
    HistoryScope,
    _render_body,
)

_NOW = datetime(2026, 7, 14, tzinfo=UTC)


def _contact() -> Contact:
    return Contact.model_validate(
        {
            "id": 1,
            "name": None,
            "city": None,
            "age": None,
            "height": None,
            "weight": None,
            "children_count": None,
            "cesarean_count": None,
            "blood_type": None,
            "created_at": _NOW,
            "updated_at": _NOW,
        }
    )


def _verdict_event(
    id_: int,
    *,
    duty: str = "surrogate_verdict",
    plan: list[dict[str, Any]] | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=EventType.DOCTOR_VERDICT,
        payload={
            "duty": duty,
            "kind": "cure_first",
            "motivation": "анемия — гемоглобин 90",
            "plan": plan if plan is not None else [],
        },
        created_at=_NOW,
        created_by=555,
    )


def _builder(events: list[CandidateEvent]) -> AdvisorContextBuilder:
    card = PotentialCardData(
        contact=_contact(),
        phones=[],
        events=events,
        period=PeriodState(),
        coke=CokeState(),
        analyses=AnalysesState(),
        track_c=OtherTrackState(),
    )
    fetcher = AsyncMock()
    fetcher.fetch_card.return_value = card
    passports = AsyncMock()
    passports.latest_for_contact.return_value = None
    return AdvisorContextBuilder(fetcher, passports)


def test_renders_doctor_1_verdict_with_motivation_and_plan() -> None:
    body = _render_body(
        _verdict_event(2, plan=[{"order": 1}, {"order": 2}])
    )
    assert body == (
        "doctor 1 verdict: cure_first — «анемия — гемоглобин 90» (plan: 2 steps)"
    )


def test_renders_doctor_2_verdict_without_plan_suffix() -> None:
    body = _render_body(_verdict_event(2, duty="donor_verdict"))
    assert body == "doctor 2 verdict: cure_first — «анемия — гемоглобин 90»"


async def test_doctor_scope_includes_the_verdict_event() -> None:
    events = [
        CandidateEvent(
            id=1,
            contact_id=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload={},
            created_at=_NOW,
            created_by=0,
        ),
        _verdict_event(2),
    ]
    ctx = await _builder(events).build_advisor_context(
        contact_id=1, telegram_id=0, scope=HistoryScope.DOCTOR
    )
    assert "doctor 1 verdict: cure_first" in ctx


def test_renders_approved_verdict_without_dangling_quotes() -> None:
    # f7 policy B: approved may carry NO motivation — no empty «» in HISTORY.
    ev = _verdict_event(3)
    ev = CandidateEvent(
        id=3,
        contact_id=1,
        event_type=EventType.DOCTOR_VERDICT,
        payload={"duty": "surrogate_verdict", "kind": "approved", "motivation": ""},
        created_at=_NOW,
        created_by=555,
    )
    body = _render_body(ev)
    assert body == "doctor 1 verdict: approved"
    assert "«" not in body


def test_renders_repeat_entry_decision() -> None:
    ev = CandidateEvent(
        id=4,
        contact_id=1,
        event_type=EventType.REPEAT_ENTRY_DECISION,
        payload={
            "answer": "when",
            "when_date": "2026-09-01",
            "note": "не раньше сентября",
            "clinician_kind": "nurse",
        },
        created_at=_NOW,
        created_by=555,
    )
    body = _render_body(ev)
    assert body == (
        "repeat-entry ruling (nurse): when from 2026-09-01 — «не раньше сентября»"
    )
