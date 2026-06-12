"""Effective program — persisted program_type collapsed with the donor-verdict
chain (S15c1 §3.1, extended for 'donor' in smart-normalizer Part B / B5).
Rejection downgrades the EFFECTIVE program to 'surrogate' without touching the
persisted column; approval keeps a pure 'donor' a 'donor'."""

from __future__ import annotations

from typing import TYPE_CHECKING

from potential.models.enums import EventType

if TYPE_CHECKING:
    from collections.abc import Iterable

    from potential.models.candidate_event import CandidateEvent

_DONOR_PROGRAMS = ("surrogate_donor", "donor")


def latest_donor_verdict(events: Iterable[CandidateEvent]) -> str | None:
    verdict: str | None = None
    for ev in events:
        if ev.event_type == EventType.ANALYSIS_DONOR_RESULT:
            verdict = ev.payload.get("verdict")
    return verdict


def compute_effective_program(
    program_type: str | None,
    events: Iterable[CandidateEvent],
) -> str | None:
    if program_type not in _DONOR_PROGRAMS:
        return program_type
    if latest_donor_verdict(events) == "rejected":
        return "surrogate"
    return program_type
