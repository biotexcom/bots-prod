"""FinalePreconditions -- frozen result of compute_finale_preconditions.

Returned by `apps.potential.services.track_state.finale_preconditions.
compute_finale_preconditions`. Carries the resolved precondition flag plus the
event ids (`previous_coke_event_id`, `previous_analysis_event_id`) that the
finale-write transaction will reference inside the `contact_joined_program`
event payload (see `docs/potential/final-flow.md`).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FinalePreconditions:
    """Pure result; no behaviour, no I/O.

    `met=True` iff both `previous_coke_event_id` and `previous_analysis_event_id`
    are non-None AND no finalization event has yet appeared in the contact's
    history (per `final-flow.md` "Условие активности"). Field order is part of
    the public contract -- swapping the two id fields would silently corrupt
    the finale-write transaction.
    """

    met: bool
    previous_coke_event_id: int | None
    previous_analysis_event_id: int | None
