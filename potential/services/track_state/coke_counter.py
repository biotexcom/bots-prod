"""Phase S14 §7.6 + Rule 3 — coke-cycle counter for main / sub card header.

Pure function. Returns the latest coke cycle's `(day_number, 21)` so the
header can render `🎯 Сурмама 18/21` (Rule 3 — `день` removed in S14 part
7 simplification). When no coke event ever fired, returns None and the
caller hides the counter.

Day-counting rules:
* `start_date` (from `ACTION_SCHEDULED kind=coke_course` payload) is day 1.
* `today >= start_date` for active cycles → `(today - start) + 1`, capped
  at 21 even if the trainee overran without closing.
* On `ACTION_COMPLETED reason_code=coke_course_finished` or
  `ACTION_CANCELLED reason_code=stopped_coke`: the counter freezes at
  `(close_date - start) + 1`. Subsequent renders display this frozen
  value indefinitely (Rule 3 — counter persists across closure).
* A fresh `ACTION_SCHEDULED kind=coke_course` resets counter — only the
  newest cycle is reported.

Forward-compat: when Phase S14 Task 11.1 introduces the `coke_extended`
event (new pack via `[📅 Продлить]`), it'll behave like a fresh
`coke_course` start (different `event_type` + payload shape but same
semantics — new cycle, new start_date). The current implementation
recognizes only `coke_course`; the new event type wires in via Task
11.1's modification to this helper.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Final

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ReasonCode

_CYCLE_LENGTH: Final[int] = 21


def _is_coke_start(event: CandidateEvent) -> bool:
    if event.event_type == EventType.COKE_EXTENDED:
        return True
    return (
        event.event_type == EventType.ACTION_SCHEDULED
        and event.payload.get("kind") == "coke_course"
    )


def _is_coke_close(event: CandidateEvent) -> bool:
    if event.event_type == EventType.ACTION_COMPLETED:
        return event.payload.get("reason_code") == ReasonCode.COKE_COURSE_FINISHED.value
    if event.event_type == EventType.ACTION_CANCELLED:
        return event.payload.get("reason_code") == ReasonCode.STOPPED_COKE.value
    return False


def compute_last_coke_cycle(
    events: Iterable[CandidateEvent],
    *,
    today: date,
) -> tuple[int, int] | None:
    """Return `(day_of_cycle, 21)` for the most recent coke cycle, or None."""
    start_date: date | None = None
    closed_at: date | None = None
    for ev in events:
        if _is_coke_start(ev):
            raw = ev.payload.get("start_date")
            if not raw:
                continue
            start_date = date.fromisoformat(str(raw))
            closed_at = None  # new cycle resets prior closure
        elif _is_coke_close(ev) and start_date is not None and closed_at is None:
            raw = ev.payload.get("end_date") or ev.payload.get("stop_date")
            closed_at = (
                date.fromisoformat(str(raw)) if raw else ev.created_at.date()
            )
    if start_date is None:
        return None
    reference = closed_at if closed_at is not None else today
    day = max(1, (reference - start_date).days + 1)
    day_capped = min(day, _CYCLE_LENGTH)
    return (day_capped, _CYCLE_LENGTH)
