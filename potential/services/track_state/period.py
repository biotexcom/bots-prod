"""compute_track_a -- pure event-sourcing fold for Track A (period + coke).

The fold processes events in chronological order (the order
`CandidateEventsRepository.get_for_contact` returns -- `ORDER BY created_at, id`)
and keeps only Track A events. Returns a frozen `PeriodTrackState` carrying every
field the renderer or the next handler needs.

Rules (period-flow.md + main-card.md):
- Track A events:
    * ACTION_SCHEDULED with payload.kind == "period_waiting" -> opens / starts a
      waiting cycle.
    * ACTION_SCHEDULED with payload.kind == "coke_course" -> opens an active coke
      cycle.
    * ACTION_EXTENDED referencing a Track A event -> bumps expected_date +
      extension_count.
    * ACTION_COMPLETED with reason_code == "period_started" -> transitions
      waiting -> started.
    * ACTION_COMPLETED with reason_code == "coke_course_finished" -> closes coke.
    * ACTION_CANCELLED with reason_code in {"period_cancelled", "stopped_coke"}
      -> closes the sub-cycle.
- Closed states stay until a new ACTION_SCHEDULED period_waiting / coke_course
  resets the cycle.

Phase S31: period_kind and coke_kind are independent state machines.
period_full_*/coke_full_* are isolated accordion fields per subtrack.
"""

from __future__ import annotations

from collections.abc import Iterable
from copy import replace
from datetime import date
from typing import Any, Final

import structlog

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ReasonCode
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import CokeState, PeriodState, PeriodTrackState

logger = structlog.get_logger(__name__)

_TRACK_A_SCHEDULED_KINDS: Final[frozenset[str]] = frozenset(
    {"period_waiting", "coke_course"},
)
_TRACK_A_REASON_CODES: Final[frozenset[str]] = frozenset(
    {
        ReasonCode.PERIOD_STARTED.value,
        ReasonCode.COKE_COURSE_FINISHED.value,
        ReasonCode.PERIOD_CANCELLED.value,
        ReasonCode.STOPPED_COKE.value,
    },
)


def _is_track_a(event: CandidateEvent) -> bool:
    """Return True if `event` is a Track A event worth folding.

    ACTION_EXTENDED events have no kind/reason_code -- they're included
    unconditionally and post-filtered inside the fold via chain membership.
    """
    p: dict[str, Any] = event.payload
    et = event.event_type
    if et == EventType.ACTION_SCHEDULED:
        return p.get("kind") in _TRACK_A_SCHEDULED_KINDS
    if et in (EventType.ACTION_COMPLETED, EventType.ACTION_CANCELLED):
        return p.get("reason_code") in _TRACK_A_REASON_CODES
    if et == EventType.COKE_EXTENDED:
        return True
    return et == EventType.ACTION_EXTENDED


def compute_track_a(
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> PeriodTrackState:
    track_events = [e for e in events if _is_track_a(e)]
    if not track_events:
        return PeriodTrackState()

    state = PeriodTrackState()
    waiting_event_id: int | None = None
    waiting_chain_ids: set[int] = set()
    coke_event_id: int | None = None
    extension_count = 0
    expected: date | None = None
    coke_start: date | None = None
    period_date: date | None = None
    period_full_ru = ""
    period_full_uz = ""
    coke_full_ru = ""
    coke_full_uz = ""

    for ev in track_events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED:
            kind = p.get("kind")
            if kind == "period_waiting":
                waiting_event_id = ev.id
                waiting_chain_ids = {ev.id}
                coke_event_id = None
                extension_count = 0
                expected = date.fromisoformat(str(p["expected_date"]))
                coke_start = None
                period_date = None
                period_full_ru = ""
                period_full_uz = ""
                coke_full_ru = ""
                coke_full_uz = ""
                state = PeriodTrackState(
                    period_kind=PeriodKind.WAITING,
                    expected=expected,
                    overdue_days=0,
                    extension_count=0,
                    waiting_event_id=waiting_event_id,
                )
            elif kind == "coke_course":
                coke_event_id = ev.id
                coke_start = date.fromisoformat(str(p["start_date"]))
                coke_full_ru = ""
                coke_full_uz = ""
                state = PeriodTrackState(
                    period_kind=PeriodKind.STARTED,
                    coke_kind=CokeKind.ACTIVE,
                    period_date=period_date,
                    coke_start=coke_start,
                    coke_day=0,
                    coke_event_id=coke_event_id,
                    period_full_ru=period_full_ru,
                    period_full_uz=period_full_uz,
                )

        elif et == EventType.COKE_EXTENDED:
            coke_full_ru = str(p.get("full_ru", ""))
            coke_full_uz = str(p.get("full_uz", ""))
            if coke_event_id is not None:
                extension_count += 1
            else:
                coke_start = date.fromisoformat(str(p["start_date"]))
                extension_count = 0
            coke_event_id = ev.id
            state = PeriodTrackState(
                period_kind=PeriodKind.STARTED,
                coke_kind=CokeKind.ACTIVE,
                period_date=period_date,
                coke_start=coke_start,
                coke_day=0,
                coke_event_id=coke_event_id,
                extension_count=extension_count,
                period_full_ru=period_full_ru,
                period_full_uz=period_full_uz,
                coke_full_ru=coke_full_ru,
                coke_full_uz=coke_full_uz,
            )

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if prev in waiting_chain_ids and expected is not None:
                extension_count += 1
                waiting_chain_ids.add(ev.id)
                expected = date.fromisoformat(str(p["new_expected_date"]))
                period_full_ru = str(p.get("full_ru", ""))
                period_full_uz = str(p.get("full_uz", ""))
                state = PeriodTrackState(
                    period_kind=PeriodKind.WAITING,
                    expected=expected,
                    overdue_days=0,
                    extension_count=extension_count,
                    waiting_event_id=waiting_event_id,
                    period_full_ru=period_full_ru,
                    period_full_uz=period_full_uz,
                )

        elif et == EventType.ACTION_COMPLETED:
            rc = p.get("reason_code")
            if rc == ReasonCode.PERIOD_STARTED.value and waiting_event_id is not None:
                raw_pd = p.get("period_date")
                period_date = date.fromisoformat(str(raw_pd)) if raw_pd else expected
                waiting_event_id = None
                waiting_chain_ids = set()
                expected = None
                extension_count = 0
                state = PeriodTrackState(
                    period_kind=PeriodKind.STARTED,
                    period_date=period_date,
                    period_full_ru=period_full_ru,
                    period_full_uz=period_full_uz,
                )
            elif (
                rc == ReasonCode.COKE_COURSE_FINISHED.value
                and coke_event_id is not None
                and coke_start is not None
            ):
                raw_end = p.get("end_date")
                closed_at = (
                    date.fromisoformat(str(raw_end))
                    if raw_end
                    else ev.created_at.date()
                )
                total_days = max(0, (closed_at - coke_start).days + 1)
                state = PeriodTrackState(
                    period_kind=PeriodKind.STARTED,
                    coke_kind=CokeKind.FINISHED,
                    period_date=period_date,
                    coke_start=coke_start,
                    closed_at=closed_at,
                    coke_total_days=total_days,
                    closed_reason_code=rc,
                    extension_count=extension_count,
                    period_full_ru=period_full_ru,
                    period_full_uz=period_full_uz,
                    coke_full_ru=coke_full_ru,
                    coke_full_uz=coke_full_uz,
                )
                coke_event_id = None

        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            reason_ru = str(p.get("full_ru", "") or p.get("short_ru", ""))
            reason_uz = str(p.get("full_uz", "") or p.get("short_uz", ""))
            payload_full_ru = str(p.get("full_ru", ""))
            payload_full_uz = str(p.get("full_uz", ""))
            if (
                rc == ReasonCode.STOPPED_COKE.value
                and coke_event_id is not None
                and coke_start is not None
            ):
                raw_stop = p.get("stop_date")
                closed_at = (
                    date.fromisoformat(str(raw_stop))
                    if raw_stop
                    else ev.created_at.date()
                )
                total_days = max(0, (closed_at - coke_start).days + 1)
                coke_full_ru = payload_full_ru
                coke_full_uz = payload_full_uz
                state = PeriodTrackState(
                    period_kind=PeriodKind.STARTED,
                    coke_kind=CokeKind.STOPPED,
                    period_date=period_date,
                    coke_start=coke_start,
                    closed_at=closed_at,
                    coke_total_days=total_days,
                    closed_reason_code=rc,
                    closed_reason_ru=reason_ru,
                    closed_reason_uz=reason_uz,
                    extension_count=extension_count,
                    period_full_ru=period_full_ru,
                    period_full_uz=period_full_uz,
                    coke_full_ru=coke_full_ru,
                    coke_full_uz=coke_full_uz,
                )
                coke_event_id = None
            elif (
                rc == ReasonCode.PERIOD_CANCELLED.value and waiting_event_id is not None
            ):
                raw_cancel = p.get("cancel_date")
                closed_at = (
                    date.fromisoformat(str(raw_cancel))
                    if raw_cancel
                    else ev.created_at.date()
                )
                period_full_ru = payload_full_ru
                period_full_uz = payload_full_uz
                state = PeriodTrackState(
                    period_kind=PeriodKind.CANCELLED,
                    expected=expected,
                    closed_at=closed_at,
                    closed_reason_code=rc,
                    closed_reason_ru=reason_ru,
                    closed_reason_uz=reason_uz,
                    period_full_ru=period_full_ru,
                    period_full_uz=period_full_uz,
                )
                waiting_event_id = None
                waiting_chain_ids = set()
                expected = None
                extension_count = 0

    # Post-fold: fill overdue_days for active waiting, coke_day for active coke.
    if state.period_kind == PeriodKind.WAITING and state.expected is not None:
        overdue = max(0, (now - state.expected).days)
        if overdue != state.overdue_days:
            state = replace(state, overdue_days=overdue)
    if state.coke_kind == CokeKind.ACTIVE and state.coke_start is not None:
        day = (now - state.coke_start).days + 1
        state = replace(state, coke_day=max(1, day))

    return state


def compute_period(
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> PeriodState:
    """Pure fold for period sub-track only.

    Handles only period_waiting / ACTION_EXTENDED / ACTION_COMPLETED(period_started)
    / ACTION_CANCELLED(period_cancelled). Coke events are silently ignored.
    """
    waiting_event_id: int | None = None
    waiting_chain_ids: set[int] = set()
    extension_count = 0
    expected: date | None = None
    period_date: date | None = None
    full_ru = ""
    full_uz = ""
    prev_close_reason: str | None = None
    state = PeriodState()

    for ev in events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED and p.get("kind") == "period_waiting":
            waiting_event_id = ev.id
            waiting_chain_ids = {ev.id}
            extension_count = 0
            expected = date.fromisoformat(str(p["expected_date"]))
            period_date = None
            full_ru = ""
            full_uz = ""
            state = PeriodState(
                kind=PeriodKind.WAITING,
                expected=expected,
                waiting_event_id=waiting_event_id,
                prev_close_reason=prev_close_reason,
            )

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if prev in waiting_chain_ids and expected is not None:
                extension_count += 1
                waiting_chain_ids.add(ev.id)
                expected = date.fromisoformat(str(p["new_expected_date"]))
                full_ru = str(p.get("full_ru", ""))
                full_uz = str(p.get("full_uz", ""))
                state = PeriodState(
                    kind=PeriodKind.WAITING,
                    expected=expected,
                    extension_count=extension_count,
                    waiting_event_id=waiting_event_id,
                    full_ru=full_ru,
                    full_uz=full_uz,
                    prev_close_reason=prev_close_reason,
                )

        elif (
            et == EventType.ACTION_COMPLETED
            and p.get("reason_code") == ReasonCode.PERIOD_STARTED.value
        ):
            if waiting_event_id is not None:
                prev_close_reason = ReasonCode.PERIOD_STARTED.value
                raw_pd = p.get("period_date")
                period_date = date.fromisoformat(str(raw_pd)) if raw_pd else expected
                waiting_event_id = None
                waiting_chain_ids = set()
                expected = None
                extension_count = 0
                state = PeriodState(
                    kind=PeriodKind.STARTED,
                    period_date=period_date,
                    full_ru=full_ru,
                    full_uz=full_uz,
                    closed_event_id=ev.id,
                )

        elif (
            et == EventType.ACTION_CANCELLED
            and p.get("reason_code") == ReasonCode.PERIOD_CANCELLED.value
        ):
            if waiting_event_id is not None:
                prev_close_reason = ReasonCode.PERIOD_CANCELLED.value
                raw_cancel = p.get("cancel_date")
                closed_at = (
                    date.fromisoformat(str(raw_cancel))
                    if raw_cancel
                    else ev.created_at.date()
                )
                full_ru = str(p.get("full_ru", ""))
                full_uz = str(p.get("full_uz", ""))
                state = PeriodState(
                    kind=PeriodKind.CANCELLED,
                    expected=expected,
                    closed_at=closed_at,
                    closed_reason_code=p.get("reason_code"),
                    closed_reason_ru=str(p.get("full_ru", "") or p.get("short_ru", "")),
                    closed_reason_uz=str(p.get("full_uz", "") or p.get("short_uz", "")),
                    full_ru=full_ru,
                    full_uz=full_uz,
                    closed_event_id=ev.id,
                )
                waiting_event_id = None
                waiting_chain_ids = set()
                expected = None
                extension_count = 0

    if state.kind == PeriodKind.WAITING and state.expected is not None:
        overdue = max(0, (now - state.expected).days)
        if overdue != state.overdue_days:
            state = replace(state, overdue_days=overdue)

    return state


def compute_coke(
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> CokeState:
    """Pure fold for coke sub-track only.

    Handles only coke_course / COKE_EXTENDED / ACTION_COMPLETED(coke_course_finished)
    / ACTION_CANCELLED(stopped_coke). Period events are silently ignored.
    Does NOT set period_kind; does NOT read period events.
    """
    coke_event_id: int | None = None
    coke_start: date | None = None
    extension_count = 0
    full_ru = ""
    full_uz = ""
    prev_close_reason: str | None = None
    state = CokeState()

    for ev in events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED and p.get("kind") == "coke_course":
            coke_event_id = ev.id
            coke_start = date.fromisoformat(str(p["start_date"]))
            extension_count = 0
            full_ru = ""
            full_uz = ""
            state = CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=coke_start,
                coke_event_id=coke_event_id,
                prev_close_reason=prev_close_reason,
            )

        elif et == EventType.COKE_EXTENDED:
            full_ru = str(p.get("full_ru", ""))
            full_uz = str(p.get("full_uz", ""))
            if coke_event_id is not None:
                extension_count += 1
            else:
                coke_start = date.fromisoformat(str(p["start_date"]))
                extension_count = 0
            coke_event_id = ev.id
            state = CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=coke_start,
                coke_event_id=coke_event_id,
                extension_count=extension_count,
                full_ru=full_ru,
                full_uz=full_uz,
            )

        elif (
            et == EventType.ACTION_COMPLETED
            and p.get("reason_code") == ReasonCode.COKE_COURSE_FINISHED.value
        ):
            if coke_event_id is not None and coke_start is not None:
                prev_close_reason = ReasonCode.COKE_COURSE_FINISHED.value
                raw_end = p.get("end_date")
                closed_at = (
                    date.fromisoformat(str(raw_end))
                    if raw_end
                    else ev.created_at.date()
                )
                total_days = max(0, (closed_at - coke_start).days + 1)
                state = CokeState(
                    kind=CokeKind.FINISHED,
                    coke_start=coke_start,
                    closed_at=closed_at,
                    coke_total_days=total_days,
                    closed_reason_code=p.get("reason_code"),
                    extension_count=extension_count,
                    full_ru=full_ru,
                    full_uz=full_uz,
                    closed_event_id=ev.id,
                )
                coke_event_id = None

        elif (
            et == EventType.ACTION_CANCELLED
            and p.get("reason_code") == ReasonCode.STOPPED_COKE.value
        ):
            if coke_event_id is not None and coke_start is not None:
                prev_close_reason = ReasonCode.STOPPED_COKE.value
                raw_stop = p.get("stop_date")
                closed_at = (
                    date.fromisoformat(str(raw_stop))
                    if raw_stop
                    else ev.created_at.date()
                )
                total_days = max(0, (closed_at - coke_start).days + 1)
                full_ru = str(p.get("full_ru", ""))
                full_uz = str(p.get("full_uz", ""))
                state = CokeState(
                    kind=CokeKind.STOPPED,
                    coke_start=coke_start,
                    closed_at=closed_at,
                    coke_total_days=total_days,
                    closed_reason_code=p.get("reason_code"),
                    closed_reason_ru=str(p.get("full_ru", "") or p.get("short_ru", "")),
                    closed_reason_uz=str(p.get("full_uz", "") or p.get("short_uz", "")),
                    extension_count=extension_count,
                    full_ru=full_ru,
                    full_uz=full_uz,
                    closed_event_id=ev.id,
                )
                coke_event_id = None

    if state.kind == CokeKind.ACTIVE and state.coke_start is not None:
        day = (now - state.coke_start).days + 1
        state = replace(state, coke_day=max(1, day))

    return state
