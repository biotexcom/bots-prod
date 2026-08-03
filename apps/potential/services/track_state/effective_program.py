"""Effective program — persisted program_type collapsed with the donor-verdict
chain (S15c1 §3.1, extended for 'donor' in smart-normalizer Part B / B5).
Rejection downgrades the EFFECTIVE program to 'surrogate' without touching the
persisted column; approval keeps a pure 'donor' a 'donor'."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import structlog

from apps.potential.models.enums import EventType, ProgramType

if TYPE_CHECKING:
    from collections.abc import Iterable

    from apps.potential.models.candidate_event import CandidateEvent

logger = structlog.get_logger(__name__)

_DONOR_PROGRAMS = (ProgramType.SURROGATE_DONOR, ProgramType.DONOR)
_REJECTED = "rejected"


def is_surrogate_reject_event(ev: CandidateEvent) -> bool:
    """Is THIS single event a surrogate rejection? The one home of the rule
    (conveyor `DOCTOR_VERDICT{duty: surrogate_verdict, kind: rejected}` OR the
    legacy `ANALYSIS_RESULT{verdict: rejected}`);
    `program_age_block.donor_switch_after_reject` reads it for its ORDERING
    question, this module for the STANDING one."""
    payload = ev.payload
    if ev.event_type == EventType.DOCTOR_VERDICT:
        return (
            payload.get("duty") == "surrogate_verdict"
            and payload.get("kind") == _REJECTED
        )
    return (
        ev.event_type == EventType.ANALYSIS_RESULT
        and payload.get("verdict") == _REJECTED
    )


def latest_surrogate_verdict(events: Iterable[CandidateEvent]) -> str | None:
    """The LATEST 🥼 ruling on the surrogate program — the conveyor verdict's
    `kind` or the legacy `ANALYSIS_RESULT.verdict`, latest wins. The mirror of
    `latest_donor_verdict`."""
    verdict: str | None = None
    for ev in events:
        if ev.event_type == EventType.ANALYSIS_RESULT:
            raw = ev.payload.get("verdict")
            verdict = None if raw is None else str(raw)
        elif (
            ev.event_type == EventType.DOCTOR_VERDICT
            and ev.payload.get("duty") == "surrogate_verdict"
        ):
            raw = ev.payload.get("kind")
            verdict = None if raw is None else str(raw)
    return verdict


def is_surrogate_rejected(events: Iterable[CandidateEvent]) -> bool:
    """True when her LATEST 🥼 ruling is a rejection — the standing block the
    entry gate reads (primary-and-transition §4.5). Contact-lifetime: it does
    NOT reset with a new cycle; only a newer doctor ruling lifts it."""
    return latest_surrogate_verdict(events) == _REJECTED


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


@dataclass(frozen=True, slots=True)
class ProgramSwitch:
    """A PROGRAM_SWITCHED the DOCTOR decided — the pair a transition crossed."""

    prev_program: str | None
    program: str


def latest_doctor_program_switch(
    events: Iterable[CandidateEvent],
) -> ProgramSwitch | None:
    """The newest doctor-decided program switch, or None (primary-and-transition
    §4.7). Only the DOCTOR orders a transition — a manager-decided switch is not
    an order and never stamps a routing duty.

    Cycle-scoped like `compute_primaries`: the lookup resets on
    ADDED_TO_PIPELINE — a transition ordered in a previous cycle did not order
    this cycle's top-up, so after re-entry the stamp falls back to program
    routing instead of resurrecting the old order's duty."""
    latest: ProgramSwitch | None = None
    for ev in events:
        if ev.event_type is EventType.ADDED_TO_PIPELINE:
            latest = None
            continue
        if (
            ev.event_type != EventType.PROGRAM_SWITCHED
            or ev.payload.get("decided_by") != "doctor"
        ):
            continue
        program = ev.payload.get("program")
        if program is None:
            logger.warning(
                "program_switch_payload_malformed",
                event_id=ev.id,
                contact_id=ev.contact_id,
            )
            continue
        prev = ev.payload.get("prev_program")
        latest = ProgramSwitch(
            prev_program=None if prev is None else str(prev), program=str(program)
        )
    return latest


def compute_effective_program(
    program_type: str | None,
    events: Iterable[CandidateEvent],
) -> str | None:
    if program_type not in _DONOR_PROGRAMS:
        return program_type
    if is_donor_rejected(events):
        return ProgramType.SURROGATE.value
    return program_type
