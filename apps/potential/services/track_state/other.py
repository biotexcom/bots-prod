"""compute_track_c -- pure event-sourcing fold for Track C ("Другое").

The fold processes events in chronological order (the order
`CandidateEventsRepository.get_for_contact` returns -- `ORDER BY created_at, id`)
and keeps only Track C events. Returns a frozen `OtherTrackState` carrying every
field the renderer or the next handler needs.

Rules (other-flow.md):
- Track C events:
    * ACTION_SCHEDULED with payload.kind == "other" -> opens an OTHER_ACTIVE
      cycle. Reads full_ru / full_uz / end_date from the payload.
    * ACTION_EXTENDED referencing a Track C event -> bumps end_date +
      extension_count.
    * ACTION_COMPLETED with reason_code == "done" -> closes as CLOSED_SUCCESS.
    * ACTION_CANCELLED with reason_code == "other_cancelled" -> closes as
      CLOSED_NEGATIVE.
- Reopen-after-close: a new ACTION_SCHEDULED(kind=other) AFTER CLOSED_* opens a
  fresh OTHER_ACTIVE state (last-event-wins, implicit in the fold since each
  ACTION_SCHEDULED resets the chain + state).

PM-S4-9: this function assumes events arrive ascending by (created_at, id). The
caller (`CandidateEventsRepository.get_for_contact`) guarantees this via
`ORDER BY created_at, id`. Out-of-order input silently corrupts the fold.
"""

from __future__ import annotations

from collections.abc import Iterable
from copy import replace
from datetime import date
from typing import Any, Final

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ReasonCode, TrackStateKind
from apps.potential.models.track_state import OtherTrackState

_CLOSED_KINDS: Final[frozenset[TrackStateKind]] = frozenset(
    {
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    },
)
_TRACK_C_REASON_CODES: Final[frozenset[str]] = frozenset(
    {
        ReasonCode.DONE.value,
        ReasonCode.OTHER_CANCELLED.value,
    },
)


def _is_track_c(event: CandidateEvent) -> bool:
    """Return True if `event` is a Track C event worth folding.

    ACTION_EXTENDED events have no kind/reason_code -- they're included
    unconditionally and post-filtered inside the fold via chain membership.
    """
    p: dict[str, Any] = event.payload
    et = event.event_type
    if et == EventType.ACTION_SCHEDULED:
        return p.get("kind") == "other"
    if et in (EventType.ACTION_COMPLETED, EventType.ACTION_CANCELLED):
        return p.get("reason_code") in _TRACK_C_REASON_CODES
    # ACTION_EXTENDED -- chain-filtered inside the fold (no kind in payload).
    return et == EventType.ACTION_EXTENDED


def compute_track_c(  # noqa: C901, PLR0915
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> OtherTrackState:
    track_events = [e for e in events if _is_track_c(e)]
    if not track_events:
        return OtherTrackState()

    state = OtherTrackState()
    other_event_id: int | None = None
    chain_ids: set[int] = set()
    extension_count = 0
    end_date: date | None = None
    prev_close_reason: str | None = None

    for ev in track_events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED and p.get("kind") == "other":
            other_event_id = ev.id
            chain_ids = {ev.id}
            extension_count = 0
            end_date = date.fromisoformat(str(p["end_date"]))
            description_ru = str(p.get("full_ru", "") or p.get("short_ru", ""))
            description_uz = str(p.get("full_uz", "") or p.get("short_uz", ""))
            full_ru = str(p.get("full_ru", ""))
            full_uz = str(p.get("full_uz", ""))
            state = OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                description_ru=description_ru,
                description_uz=description_uz,
                end_date=end_date,
                overdue_days=0,
                extension_count=0,
                other_event_id=other_event_id,
                full_ru=full_ru,
                full_uz=full_uz,
                prev_close_reason=prev_close_reason,
            )

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if prev in chain_ids and end_date is not None:
                extension_count += 1
                chain_ids.add(ev.id)
                end_date = date.fromisoformat(str(p["new_end_date"]))
                ext_full_ru = str(p.get("full_ru", ""))
                ext_full_uz = str(p.get("full_uz", ""))
                state = replace(
                    state,
                    end_date=end_date,
                    overdue_days=0,
                    extension_count=extension_count,
                    full_ru=ext_full_ru or state.full_ru,
                    full_uz=ext_full_uz or state.full_uz,
                )
            # ACTION_EXTENDED for non-Track-C events is silently ignored.

        elif et == EventType.ACTION_COMPLETED:
            rc = p.get("reason_code")
            if rc == ReasonCode.DONE.value and other_event_id is not None:
                prev_close_reason = ReasonCode.DONE.value
                comp_date_raw = p.get("completion_date")
                closed_at = (
                    date.fromisoformat(str(comp_date_raw))
                    if comp_date_raw
                    else ev.created_at.date()
                )
                state = OtherTrackState(
                    kind=TrackStateKind.CLOSED_SUCCESS,
                    description_ru=state.description_ru,
                    description_uz=state.description_uz,
                    end_date=end_date,
                    extension_count=extension_count,
                    other_event_id=other_event_id,
                    closed_at=closed_at,
                    closed_reason_code=rc,
                    full_ru=state.full_ru,
                    full_uz=state.full_uz,
                    closed_event_id=ev.id,
                )
                other_event_id = None
                chain_ids = set()
                end_date = None
                extension_count = 0

        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            if rc == ReasonCode.OTHER_CANCELLED.value and other_event_id is not None:
                prev_close_reason = ReasonCode.OTHER_CANCELLED.value
                reason_ru = str(p.get("full_ru", "") or p.get("short_ru", ""))
                reason_uz = str(p.get("full_uz", "") or p.get("short_uz", ""))
                cancel_full_ru = str(p.get("full_ru", ""))
                cancel_full_uz = str(p.get("full_uz", ""))
                cancel_date_raw = p.get("cancel_date")
                closed_at = (
                    date.fromisoformat(str(cancel_date_raw))
                    if cancel_date_raw
                    else ev.created_at.date()
                )
                state = OtherTrackState(
                    kind=TrackStateKind.CLOSED_NEGATIVE,
                    description_ru=state.description_ru,
                    description_uz=state.description_uz,
                    end_date=end_date,
                    extension_count=extension_count,
                    other_event_id=other_event_id,
                    closed_at=closed_at,
                    closed_reason_code=rc,
                    closed_reason_ru=reason_ru,
                    closed_reason_uz=reason_uz,
                    full_ru=cancel_full_ru,
                    full_uz=cancel_full_uz,
                    closed_event_id=ev.id,
                )
                other_event_id = None
                chain_ids = set()
                end_date = None
                extension_count = 0

    # Post-fold: fill overdue_days for active Track C.
    if state.kind == TrackStateKind.OTHER_ACTIVE and state.end_date is not None:
        overdue = max(0, (now - state.end_date).days)
        if overdue != state.overdue_days:
            state = replace(state, overdue_days=overdue)

    return state
