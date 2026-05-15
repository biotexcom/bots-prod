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
      waiting -> coke (the next ACTION_SCHEDULED coke_course event installs the
      state).
    * ACTION_COMPLETED with reason_code == "coke_course_finished" -> closes coke
      as CLOSED_SUCCESS.
    * ACTION_CANCELLED with reason_code in {"period_cancelled", "stopped_coke"}
      -> closes the cycle as CLOSED_NEGATIVE.
- Closed states stay until a new ACTION_SCHEDULED period_waiting / coke_course
  resets the cycle.

PM-S4-9: this function assumes events arrive ascending by (created_at, id). The
caller (`CandidateEventsRepository.get_for_contact`) guarantees this via
`ORDER BY created_at, id`. Out-of-order input silently corrupts the fold.
"""

from __future__ import annotations

from collections.abc import Iterable
from copy import replace
from datetime import date
from typing import Any, Final

import structlog

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ReasonCode, TrackStateKind
from potential.models.track_state import PeriodTrackState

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
    # ACTION_EXTENDED -- chain-filtered inside the fold (no kind in payload).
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
                state = PeriodTrackState(
                    kind=TrackStateKind.WAITING_PERIOD,
                    expected=expected,
                    overdue_days=0,
                    extension_count=0,
                    waiting_event_id=waiting_event_id,
                )
            elif kind == "coke_course":
                coke_event_id = ev.id
                coke_start = date.fromisoformat(str(p["start_date"]))
                state = PeriodTrackState(
                    kind=TrackStateKind.COKE_ACTIVE,
                    period_date=period_date,
                    coke_start=coke_start,
                    coke_day=0,  # filled at end of fold
                    coke_event_id=coke_event_id,
                )

        elif et == EventType.COKE_EXTENDED:
            full_ru_ext = str(p.get("full_ru", ""))
            full_uz_ext = str(p.get("full_uz", ""))
            if coke_event_id is not None:
                extension_count += 1
            else:
                coke_start = date.fromisoformat(str(p["start_date"]))
                extension_count = 0
            coke_event_id = ev.id
            state = PeriodTrackState(
                kind=TrackStateKind.COKE_ACTIVE,
                period_date=period_date,
                coke_start=coke_start,
                coke_day=0,
                coke_event_id=coke_event_id,
                extension_count=extension_count,
                full_ru=full_ru_ext,
                full_uz=full_uz_ext,
            )

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if prev in waiting_chain_ids and expected is not None:
                extension_count += 1
                waiting_chain_ids.add(ev.id)
                expected = date.fromisoformat(str(p["new_expected_date"]))
                ext_full_ru = str(p.get("full_ru", ""))
                ext_full_uz = str(p.get("full_uz", ""))
                state = PeriodTrackState(
                    kind=TrackStateKind.WAITING_PERIOD,
                    expected=expected,
                    overdue_days=0,
                    extension_count=extension_count,
                    waiting_event_id=waiting_event_id,
                    full_ru=ext_full_ru,
                    full_uz=ext_full_uz,
                )
            # ACTION_EXTENDED for non-Track-A events is silently ignored.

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
                    kind=TrackStateKind.WAITING_COKE,
                    period_date=period_date,
                    full_ru=state.full_ru,
                    full_uz=state.full_uz,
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
                total_days = (closed_at - coke_start).days + 1
                state = PeriodTrackState(
                    kind=TrackStateKind.CLOSED_SUCCESS,
                    period_date=period_date,
                    coke_start=coke_start,
                    closed_at=closed_at,
                    coke_total_days=total_days,
                    closed_reason_code=rc,
                    extension_count=extension_count,
                    full_ru=state.full_ru,
                    full_uz=state.full_uz,
                )
                coke_event_id = None

        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            # S13 sub-scope F: services write only canonical short_*/full_*; no
            # pre-S12 events exist in production DB (user confirmed).
            reason_ru = str(p.get("short_ru", ""))
            reason_uz = str(p.get("short_uz", ""))
            full_ru = str(p.get("full_ru", ""))
            full_uz = str(p.get("full_uz", ""))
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
                total_days = (closed_at - coke_start).days + 1
                state = PeriodTrackState(
                    kind=TrackStateKind.CLOSED_NEGATIVE,
                    period_date=period_date,
                    coke_start=coke_start,
                    closed_at=closed_at,
                    coke_total_days=total_days,
                    closed_reason_code=rc,
                    closed_reason_ru=reason_ru,
                    closed_reason_uz=reason_uz,
                    full_ru=full_ru,
                    full_uz=full_uz,
                    extension_count=extension_count,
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
                state = PeriodTrackState(
                    kind=TrackStateKind.CLOSED_NEGATIVE,
                    expected=expected,
                    closed_at=closed_at,
                    closed_reason_code=rc,
                    closed_reason_ru=reason_ru,
                    closed_reason_uz=reason_uz,
                    full_ru=full_ru,
                    full_uz=full_uz,
                )
                waiting_event_id = None
                waiting_chain_ids = set()
                expected = None
                extension_count = 0

    # Post-fold: fill overdue_days for active waiting, coke_day for active coke.
    if state.kind == TrackStateKind.WAITING_PERIOD and state.expected is not None:
        overdue = max(0, (now - state.expected).days)
        if overdue != state.overdue_days:
            state = replace(state, overdue_days=overdue)
    elif state.kind == TrackStateKind.COKE_ACTIVE and state.coke_start is not None:
        day = (now - state.coke_start).days + 1
        state = replace(state, coke_day=max(1, day))

    return state
