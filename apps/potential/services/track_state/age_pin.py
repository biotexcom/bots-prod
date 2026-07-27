"""compute_age_pin — the program age FROZEN at the moment she entered the process.

F2-65 §7 (owner 2026-07-23: «если пошла анализы сдавать и был 31 — ничего не
делаем»). `age_from_dob` recomputes daily, so a girl who entered at 31 would have
her donor door slam shut on her birthday, mid-process. The age that the program
gates read is therefore pinned at the ACTIVE cycle's entry — the send-to-lab
moment; re-entry re-pins; a birthday mid-process closes nothing. Girls who have
NOT entered keep the daily recompute.

The pin is derived from the PASSPORT date of birth, so it needs no separate belt:
a passport that surfaces mid-process and reveals an over-limit age re-pins her
age AT ENTRY from that same dob, and the limit closes immediately (owner
2026-07-27, «паспорт закрывает»). The pin shields birthdays, never a discovered
truth.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from libs.core.timezone import TASHKENT
from libs.models.age import age_from_dob


@dataclass(frozen=True, slots=True)
class AgePin:
    """The age frozen at the ACTIVE cycle's entry — empty until she enters."""

    age: int | None = None
    pinned_on: date | None = None  # the anchor event's business date
    anchor_event_id: int = 0


def compute_age_pin(
    events: Iterable[CandidateEvent],
    *,
    dob: date | None,
) -> AgePin:
    """Freeze her age at the ACTIVE cycle's send-to-lab, or return an empty pin.

    ONE pass: `added_to_pipeline` opens a NEW cycle and drops any anchor the
    previous one had (re-entry re-pins, §7); the LATEST send-to-lab inside the
    current cycle is the anchor."""
    anchor: CandidateEvent | None = None
    for ev in events:
        if ev.event_type == EventType.ADDED_TO_PIPELINE:
            anchor = None
        elif ev.event_type == EventType.SENT_TO_LAB:
            anchor = ev
    if anchor is None or dob is None:
        return AgePin()
    # Business date, not the UTC calendar day (timezone.md): a 21:30 UTC send is
    # already the next day in Tashkent, and the pin must read her local entry day.
    pinned_on = anchor.created_at.astimezone(TASHKENT).date()
    return AgePin(
        age=age_from_dob(dob, today=pinned_on),
        pinned_on=pinned_on,
        anchor_event_id=anchor.id,
    )


__all__ = ["AgePin", "compute_age_pin"]
