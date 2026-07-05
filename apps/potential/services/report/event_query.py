"""Single home for the report's event/payload predicates over
list[CandidateEvent] (DRY: was duplicated across summary_tables + detailed_rows +
girl_sort). Stays in potential/ — CandidateEvent is a potential model (monorepo
boundary, contract §1.4)."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType

type _Window = tuple[date, date]

# The `kind` of an ACTION_SCHEDULED event (the seven stage kinds in the system).
type ScheduledKind = Literal[
    "period_waiting",
    "coke_course",
    "analysis",
    "doctor_1st",
    "treatment",
    "doctor_2nd",
    "other",
]
# The reason_code values passed to `cancelled` (the report's cancel checks).
type CancelReason = Literal[
    "other_cancelled",
    "period_cancelled",
    "no_show",
    "not_treated",
]

# Every payload key that can hold a date, scanned by priority (first present
# wins) — mirrors the advisor HISTORY date-key scan, kills the «?» bug.
_DATE_KEYS: tuple[str, ...] = (
    "start_date",
    "appointment_date",
    "scheduled_date",
    "expected_date",
    "end_date",
    "donor_expected_at",
    "period_date",
    "skip_date",
    "not_flown_date",
    "new_result_date",
    "new_appointment_date",
    "new_scheduled_date",
    "new_expected_date",
    "new_end_date",
    "new_date",
    "verdict_date",
    "rejection_date",
    "joined_date",
    "result_date",
    "date",
    "submitted_at",
    "cancel_date",
    "stop_date",
    "completion_date",
)


def has(events: list[CandidateEvent], etype: EventType) -> bool:
    return any(e.event_type == etype for e in events)


def in_window(events: list[CandidateEvent], window: _Window) -> list[CandidateEvent]:
    start, end = window
    return [e for e in events if start <= e.created_at.date() <= end]


def scheduled(events: list[CandidateEvent], kind: ScheduledKind) -> bool:
    return any(
        (e.event_type == EventType.ACTION_SCHEDULED and e.payload.get("kind") == kind)
        # 1c §4.6 (plan C18): a brain lab-dispatch starts the analyses stage —
        # the funnel must count it or brain-sent girls disappear from the report.
        or (kind == "analysis" and e.event_type == EventType.SENT_TO_LAB)
        for e in events
    )


def cancelled(events: list[CandidateEvent], reason: CancelReason) -> bool:
    return any(
        (
            e.event_type == EventType.ACTION_CANCELLED
            and e.payload.get("reason_code") == reason
        )
        # 1d §D-4.4: the lab's auto-close IS the funnel's no-show. `has()`
        # semantics are boolean per girl, so the reasoned ACTION_CANCELLED
        # (no_show) that later supersedes it never double-counts.
        or (reason == "no_show" and e.event_type == EventType.LAB_NO_SHOW)
        for e in events
    )


def disposition(events: list[CandidateEvent]) -> str | None:
    for e in events:
        if e.event_type == EventType.ADDED_TO_PIPELINE:
            return e.payload.get("disposition")
    return None


def parse_date(value: Any) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def resolve_date(payload: dict[str, Any]) -> date | None:
    for key in _DATE_KEYS:
        if key in payload:
            d = parse_date(payload[key])
            if d is not None:
                return d
    return None
