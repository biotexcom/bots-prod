"""Phase S15c1 §3.1 — effective program for the main-card header.

Pure event-sourcing helper: collapses `Contact.program_type` (set once at
program-choice time, S15b) and the donor-verdict event chain into the
string the header renderer should display.

Per design §2.4, donor rejection downgrades the **effective** program from
`surrogate_donor` to `surrogate` without touching the persisted column.
"""

from __future__ import annotations

from collections.abc import Iterable

from call_bot.models.contact import Contact
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType


def compute_effective_program(
    contact: Contact,
    events: Iterable[CandidateEvent],
) -> str | None:
    if contact.program_type != "surrogate_donor":
        return contact.program_type
    for ev in reversed(list(events)):
        if ev.event_type == EventType.ANALYSIS_DONOR_RESULT:
            verdict = ev.payload.get("verdict")
            return "surrogate" if verdict == "rejected" else "surrogate_donor"
    return "surrogate_donor"
