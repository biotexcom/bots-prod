"""compute_finale_preconditions -- pure precondition check for [Финал].

The `[🏁 Финал]` button on the main card is "active" iff:

1. Track A has a `coke_course_finished` event somewhere in the chain
   (`ACTION_COMPLETED` with `payload.reason_code == "coke_course_finished"`).
2. Track B's MOST RECENT `analysis_result` has `verdict == "ok"`.
   A later `analysis_result(verdict=treatment_needed|rejected)` SUPERSEDES an
   earlier `ok` -- the cycle must be redone (per `final-flow.md` "Шаг 1
   - выбор исхода").
3. NO finalization event (`CONTACT_ARCHIVED`, `CONTACT_RETURNED_TO_QUEUE`,
   `CONTACT_JOINED_PROGRAM`, `CONTACT_NOT_JOINED_PROGRAM`, `CONTACT_REJECTED`)
   has appeared yet -- once finalized the contact's pipeline lifecycle is over.

Implementation notes:
- Single backward pass over `reversed(events)` with two slots and an early
  break when both decisions are locked. Renders on every card -- O(n) once,
  not O(n^2).
- Pure: no logging, no I/O. Caller logs the result (see structured-logging
  rule -- pure folds stay quiet).
- Event ordering: caller (`CandidateEventsRepository.get_for_contact`) returns
  events ascending by `(created_at, id)`. We iterate backwards so the first
  `analysis_result` we see is the most recent one (supersession rule).
- When `met=False`, both id fields are `None` -- the dataclass invariant is
  "ids are populated iff met=True". This avoids ambiguous half-populated
  results that callers could accidentally use in a write transaction.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ReasonCode
from apps.potential.models.finale import FinalePreconditions

_FINALIZATION_EVENT_TYPES: Final[frozenset[EventType]] = frozenset(
    {
        EventType.CONTACT_ARCHIVED,
        EventType.CONTACT_RETURNED_TO_QUEUE,
        EventType.CONTACT_JOINED_PROGRAM,
        EventType.CONTACT_NOT_JOINED_PROGRAM,
        EventType.CONTACT_REJECTED,
        EventType.FLOWN,
    },
)
_NOT_MET: Final[FinalePreconditions] = FinalePreconditions(
    met=False,
    previous_coke_event_id=None,
    previous_analysis_event_id=None,
)


def compute_finale_preconditions(
    events: Iterable[CandidateEvent],
) -> FinalePreconditions:
    """Return the resolved finale precondition flag + supporting event ids."""
    events_list = events if isinstance(events, list) else list(events)

    coke_id: int | None = None
    analysis_id: int | None = None
    analysis_seen = False  # locks at first ANALYSIS_RESULT in reverse order

    # NOTE: scan the entire list (no early break). Even if both target ids are
    # already set, an earlier (chronologically prior) finalization event must
    # still force met=False. Hypothesis-generated test cases construct event
    # chains where a CONTACT_REJECTED appears earlier than a coke_course_finished
    # / analysis_result(ok); business rules say any finalization in the chain
    # ends the lifecycle, so the precondition must not pass.
    for ev in reversed(events_list):
        if ev.event_type in _FINALIZATION_EVENT_TYPES:
            return _NOT_MET

        et = ev.event_type
        if not analysis_seen and et == EventType.ANALYSIS_RESULT:
            analysis_seen = True
            if ev.payload.get("verdict") == "ok":
                analysis_id = ev.id
            # else: latest analysis verdict is treatment_needed / rejected ->
            # earlier `ok` (if any) is superseded; analysis_id stays None.
        elif (
            coke_id is None
            and et == EventType.ACTION_COMPLETED
            and ev.payload.get("reason_code") == ReasonCode.COKE_COURSE_FINISHED.value
        ):
            coke_id = ev.id

    if coke_id is None or analysis_id is None:
        return _NOT_MET
    return FinalePreconditions(
        met=True,
        previous_coke_event_id=coke_id,
        previous_analysis_event_id=analysis_id,
    )
