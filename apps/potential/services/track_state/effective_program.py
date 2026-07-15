"""Effective program — persisted program_type collapsed with the donor-verdict
chain (S15c1 §3.1, extended for 'donor' in smart-normalizer Part B / B5).
Rejection downgrades the EFFECTIVE program to 'surrogate' without touching the
persisted column; approval keeps a pure 'donor' a 'donor'."""

from __future__ import annotations

from typing import TYPE_CHECKING

from apps.potential.models.enums import EventType, ProgramType

if TYPE_CHECKING:
    from collections.abc import Iterable

    from apps.potential.models.candidate_event import CandidateEvent

_DONOR_PROGRAMS = (ProgramType.SURROGATE_DONOR, ProgramType.DONOR)


def latest_donor_verdict(events: Iterable[CandidateEvent]) -> str | None:
    verdict: str | None = None
    for ev in events:
        if ev.event_type == EventType.ANALYSIS_DONOR_RESULT:
            raw = ev.payload.get("verdict")
            verdict = None if raw is None else str(raw)
        elif (
            ev.event_type == EventType.DOCTOR_VERDICT
            and ev.payload.get("duty") == "donor_verdict"
        ):
            # ф6 Clarify 2: the conveyor donor verdict IS the 🥼🥼 verdict — its
            # kind (approved/cure_first/rejected) collapses the effective program
            # exactly like the legacy ANALYSIS_DONOR_RESULT verdict did.
            raw = ev.payload.get("kind")
            verdict = None if raw is None else str(raw)
    return verdict


def is_donor_rejected(events: Iterable[CandidateEvent]) -> bool:
    """True when the LATEST 🥼🥼 verdict is a rejection (B10 block / B5
    downgrade) — the single home of the "rejected" payload literal."""
    return latest_donor_verdict(events) == "rejected"


def compute_effective_program(
    program_type: str | None,
    events: Iterable[CandidateEvent],
) -> str | None:
    if program_type not in _DONOR_PROGRAMS:
        return program_type
    if is_donor_rejected(events):
        return ProgramType.SURROGATE.value
    return program_type
