"""event_query: the single home for the report's event/payload predicates."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.report import event_query as eq


def _ev(etype: EventType, payload: dict[str, Any], day: int = 5) -> CandidateEvent:
    return CandidateEvent(
        id=1,
        contact_id=1,
        event_type=etype,
        payload=payload,
        created_at=datetime(2026, 6, day, tzinfo=UTC),
        created_by=1,
    )


def test_has() -> None:
    evs = [_ev(EventType.DIF_INJECTED, {})]
    assert eq.has(evs, EventType.DIF_INJECTED) is True
    assert eq.has(evs, EventType.FLOWN) is False


def test_in_window() -> None:
    evs = [
        _ev(EventType.ADDED_TO_PIPELINE, {}, day=3),
        _ev(EventType.FLOWN, {}, day=20),
    ]
    win = eq.in_window(evs, (date(2026, 6, 1), date(2026, 6, 10)))
    assert [e.event_type for e in win] == [EventType.ADDED_TO_PIPELINE]


def test_scheduled_and_cancelled() -> None:
    sched = [_ev(EventType.ACTION_SCHEDULED, {"kind": "treatment"})]
    assert eq.scheduled(sched, "treatment") is True
    assert eq.scheduled(sched, "coke_course") is False
    canc = [_ev(EventType.ACTION_CANCELLED, {"reason_code": "no_show"})]
    assert eq.cancelled(canc, "no_show") is True


def test_disposition() -> None:
    evs = [_ev(EventType.ADDED_TO_PIPELINE, {"disposition": "manually_added"})]
    assert eq.disposition(evs) == "manually_added"
    assert eq.disposition([]) is None


def test_resolve_and_parse_date() -> None:
    assert eq.parse_date("2026-06-05") == date(2026, 6, 5)
    assert eq.parse_date("nonsense") is None
    assert eq.resolve_date({"appointment_date": "2026-06-05"}) == date(2026, 6, 5)


def test_scheduled_analysis_counts_sent_to_lab() -> None:
    # 1c §4.6 / plan C18: the funnel must not undercount brain dispatches.
    evs = [_ev(EventType.SENT_TO_LAB, {"appointment_date": "2026-06-07"})]
    assert eq.scheduled(evs, "analysis") is True
    assert eq.scheduled(evs, "treatment") is False
