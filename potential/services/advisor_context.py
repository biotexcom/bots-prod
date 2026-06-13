"""AdvisorContextBuilder — HISTORY + CURRENT STATE blocks for the curator prompt.

Design 2026-06-11 §4.2/D13: the builder performs one card fetch and is invoked
only on the FIRST input of a flow (caller-gated); chronology bounded
by the LATEST added_to_pipeline (strictly nothing from a previous cycle — not
even a marker); contact_reassigned renders as a transfer line INSIDE the
chronology; embedded full_ru note texts are quoted verbatim (they are data).
All labels English — the model translates per OUTPUT-LANGUAGE.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import structlog

from potential.models.enums import EventType, TrackBStageKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from enum import StrEnum

    from potential.models.candidate_event import CandidateEvent
    from potential.models.card_data import PotentialCardData
    from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)

# action_scheduled / action_* payload "kind" → English step name
# (values verified against the event writers, Task A1 Step 1).
_KIND_EN: dict[str, str] = {
    "period_waiting": "period waiting",
    "coke_course": "contraceptive course",
    "analysis": "analyses",
    "treatment": "treatment",
    "doctor_1st": "doctor 1st visit",
    "doctor_2nd": "doctor 2nd visit",
    "other": "Other blocker",
}


# The action date lives under a kind-specific key (each writer service names
# it after its own field). A payload carries exactly one of these, so scan the
# known keys and take the first present — new_* (reschedules) first, then the
# first-input keys. New writer key → add it here (verified against the services).
_DATE_KEYS: tuple[str, ...] = (
    "new_appointment_date",
    "new_expected_date",
    "new_start_date",
    "new_end_date",
    "new_date",
    "appointment_date",
    "expected_date",
    "start_date",
    "end_date",
    "scheduled_date",
    "date",
)


def _q(p: dict[str, Any]) -> str:
    text = str(p.get("full_ru", "") or "")
    return f" «{text}»" if text else ""


def _date(p: dict[str, Any]) -> str:
    for key in _DATE_KEYS:
        value = p.get(key)
        if value:
            return str(value)
    return "?"


def _kind(p: dict[str, Any]) -> str:
    raw = str(p.get("kind", "") or "")
    return _KIND_EN.get(raw, raw or "action")


def _render_generic(ev: CandidateEvent, p: dict[str, Any]) -> str:
    return f"{str(ev.event_type).replace('_', ' ')}{_q(p)}"


_EVENT_RENDERERS: dict[EventType, Callable[[CandidateEvent, dict[str, Any]], str]] = {
    EventType.ADDED_TO_PIPELINE: lambda ev, p: "added to pipeline",
    EventType.ACTION_SCHEDULED: lambda ev, p: (
        f"{_kind(p)} scheduled for {_date(p)}{_q(p)}"
    ),
    EventType.ACTION_EXTENDED: lambda ev, p: (
        f"{_kind(p)} rescheduled to {_date(p)}{_q(p)}"
    ),
    EventType.ACTION_CANCELLED: lambda ev, p: f"{_kind(p)} cancelled{_q(p)}",
    EventType.ACTION_COMPLETED: lambda ev, p: f"{_kind(p)} completed{_q(p)}",
    EventType.ANALYSIS_SUBMITTED: lambda ev, p: f"analyses submitted{_q(p)}",
    EventType.ANALYSIS_RESULT: lambda ev, p: (
        f"doctor's verdict: {p.get('verdict', '?')}{_q(p)}"
    ),
    EventType.ANALYSIS_DONOR_RESULT: lambda ev, p: (
        f"2nd doctor donor verdict: {p.get('verdict', '?')}{_q(p)}"
    ),
    EventType.CONTACT_REJECTED: lambda ev, p: (
        f"doctor rejected the candidate (global stop){_q(p)}"
    ),
    EventType.CONTACT_ARCHIVED: lambda ev, p: f"archived{_q(p)}",
    EventType.CONTACT_RETURNED_TO_QUEUE: lambda ev, p: (
        f"returned to the call queue{_q(p)}"
    ),
    EventType.CONTACT_JOINED_PROGRAM: lambda ev, p: "joined the program",
    EventType.CONTACT_NOT_JOINED_PROGRAM: lambda ev, p: f"did not join{_q(p)}",
    EventType.COKE_EXTENDED: lambda ev, p: f"contraceptive course extended{_q(p)}",
    EventType.DIF_INJECTED: lambda ev, p: "Diferelin injected",
    EventType.DIF_SKIPPED: lambda ev, p: f"Diferelin injection cancelled{_q(p)}",
    EventType.DIF_RESCHEDULED: lambda ev, p: (
        f"Diferelin rescheduled to {_date(p)}{_q(p)}"
    ),
    EventType.FLOWN: lambda ev, p: "flew out — joined the program",
    EventType.NOT_FLOWN: lambda ev, p: f"did not fly{_q(p)}",
    EventType.FLIGHT_RESCHEDULED: lambda ev, p: (
        f"flight rescheduled to {_date(p)}{_q(p)}"
    ),
    EventType.CONTACT_REASSIGNED: lambda ev, p: (
        f"transferred to manager {p.get('to_manager_name', '?')}"
    ),
}


def _render_event(ev: CandidateEvent) -> str:
    p = ev.payload or {}
    body = _EVENT_RENDERERS.get(ev.event_type, _render_generic)(ev, p)
    return f"{ev.created_at.date().isoformat()} — {body}"


def _current_cycle(events: list[CandidateEvent]) -> list[CandidateEvent]:
    """D13: everything since the LATEST added_to_pipeline, nothing before."""
    start = 0
    for i, ev in enumerate(events):
        if ev.event_type == EventType.ADDED_TO_PIPELINE:
            start = i
    return events[start:]


def _stage(label: str, kind: StrEnum, detail: str = "") -> str:
    k = str(kind)
    status = "none" if k == "empty" else k.replace("_", " ")
    return f"{label}: {status}{detail}"


def _render_current_state(card: PotentialCardData) -> str:
    parts: list[str] = []
    period_detail = (
        f" (expected {card.period.expected})" if card.period.expected else ""
    )
    parts.append(_stage("period", card.period.kind, period_detail))
    coke_detail = (
        f" (day {card.coke.coke_day}/{card.coke.coke_total_days})"
        if card.coke.coke_day
        else ""
    )
    parts.append(_stage("coke", card.coke.kind, coke_detail))
    an = card.analyses
    an_detail = ""
    if an.kind == TrackBStageKind.ACTIVE and an.appointment_date:
        an_detail = f" (appointment {an.appointment_date})"
    elif an.submitted_at:
        an_detail = f" (submitted {an.submitted_at})"
    parts.append(_stage("analyses", an.kind, an_detail))
    d1_detail = (
        f" (visit {card.doctor_1st.scheduled_date})"
        if card.doctor_1st.scheduled_date
        else ""
    )
    parts.append(_stage("doctor 1st", card.doctor_1st.kind, d1_detail))
    tr = card.treatment
    if tr.kind == TrackBStageKind.ACTIVE and tr.treatment_end_date:
        parts.append(f"treatment: active until {tr.treatment_end_date}")
    else:
        parts.append(_stage("treatment", tr.kind))
    parts.append(_stage("doctor 2nd", card.doctor_2nd.kind))
    parts.append(_stage("Other blocker", card.track_c.kind))
    if card.track_d.dif_date:
        parts.append(f"DIF: {card.track_d.dif_date}")
    if card.track_d.flight_date:
        parts.append(f"flight: {card.track_d.flight_date}")
    return "; ".join(parts)


class AdvisorContextBuilder:
    __slots__ = ("_card_fetcher",)

    def __init__(self, card_fetcher: CardFetcher) -> None:
        self._card_fetcher = card_fetcher

    async def build_advisor_context(self, *, contact_id: int, telegram_id: int) -> str:
        card = await self._card_fetcher.fetch_card(
            contact_id=contact_id, telegram_id=telegram_id
        )
        events = _current_cycle(card.events)
        history = "\n".join(_render_event(ev) for ev in events) or "(no events)"
        return f"HISTORY:\n{history}\nCURRENT STATE:\n{_render_current_state(card)}"
