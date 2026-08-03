"""duty_routing — which doctor OWNS a round (primary-and-transition §4.7).

Three pure answers, one home, so a fourth site can never spell the mapping a
fourth way: by the girl's program (the default conveyor route), by the plan step
a send executes, and by the program pair a doctor-authorized transition crossed.
"""

from __future__ import annotations

from apps.potential.models.enums import ProgramType
from apps.potential.services.track_state.verdict_plan import (
    DUTY_TO_DOCTOR,
    PlanDoctor,
)
from libs.doctor_link import DoctorLinkDuty

# The components a program is made of — a transition routes to the side it ADDS.
_COMPONENTS: dict[str, frozenset[str]] = {
    ProgramType.SURROGATE.value: frozenset({"s"}),
    ProgramType.DONOR.value: frozenset({"d"}),
    ProgramType.SURROGATE_DONOR.value: frozenset({"s", "d"}),
}

# Derived from DUTY_TO_DOCTOR (imported above), so the two can never drift
# apart; the keys==duties lock lives in test_duty_routing.py.
_DOCTOR_TO_DUTY: dict[PlanDoctor, DoctorLinkDuty] = {
    doctor: duty  # type: ignore[misc]
    for duty, doctor in DUTY_TO_DOCTOR.items()
}


def duty_for_program(program: str) -> DoctorLinkDuty:
    """The conveyor's default route: a pure donor round is the 2nd doctor's,
    everything else the 1st's."""
    return "donor_verdict" if program == ProgramType.DONOR else "surrogate_verdict"


def duty_for_plan_doctor(doctor: PlanDoctor) -> DoctorLinkDuty:
    """The inverse of `verdict_plan.DUTY_TO_DOCTOR` — DERIVED from that ONE map,
    so the two can never drift."""
    return _DOCTOR_TO_DUTY[doctor]


def duty_for_transition(prev: str | None, new: str) -> DoctorLinkDuty | None:
    """A doctor-authorized transition routes to the side it ADDED: a new donor
    component is the 2nd doctor's round, a new surrogate component the 1st's.
    None when nothing was added (no change, or a pure narrowing).

    An unknown program string yields an empty component set → None, so a
    malformed payload never routes a girl blind. The one both-at-once case —
    a malformed `prev` making every component of `new` count as added —
    resolves donor-first by the check order below."""
    if prev is None:
        return None  # a first SET is not a transition — nothing was crossed
    added = _COMPONENTS.get(new, frozenset()) - _COMPONENTS.get(prev, frozenset())
    if "d" in added:
        return "donor_verdict"
    if "s" in added:
        return "surrogate_verdict"
    return None
