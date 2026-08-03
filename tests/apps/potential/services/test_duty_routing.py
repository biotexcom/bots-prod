"""duty_routing — which doctor OWNS a round (primary-and-transition §4.7)."""

from __future__ import annotations

from typing import get_args

import pytest

from apps.potential.models.enums import ProgramType
from apps.potential.services.duty_routing import (
    duty_for_plan_doctor,
    duty_for_program,
    duty_for_transition,
)
from apps.potential.services.track_state.verdict_plan import DUTY_TO_DOCTOR
from libs.doctor_link import DoctorLinkDuty


@pytest.mark.parametrize(
    ("program", "expected"),
    [
        (ProgramType.DONOR.value, "donor_verdict"),
        (ProgramType.SURROGATE.value, "surrogate_verdict"),
        (ProgramType.SURROGATE_DONOR.value, "surrogate_verdict"),
    ],
)
def test_the_conveyor_default_route_follows_the_program(
    program: str, expected: str
) -> None:
    # A pure donor round is the 2nd doctor's; everything else the 1st's.
    assert duty_for_program(program) == expected


@pytest.mark.parametrize(
    ("doctor", "expected"),
    [("doctor_1st", "surrogate_verdict"), ("doctor_2nd", "donor_verdict")],
)
def test_a_plan_step_routes_to_its_own_doctor(doctor: str, expected: str) -> None:
    # DERIVED from verdict_plan.DUTY_TO_DOCTOR, so the two can never drift.
    assert duty_for_plan_doctor(doctor) == expected  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("prev", "new", "expected"),
    [
        ("surrogate", "surrogate_donor", "donor_verdict"),
        ("surrogate", "donor", "donor_verdict"),
        ("donor", "surrogate_donor", "surrogate_verdict"),
        ("donor", "surrogate", "surrogate_verdict"),
        ("surrogate_donor", "surrogate", None),  # narrowing adds nothing
        ("surrogate_donor", "donor", None),  # narrowing adds nothing
        ("surrogate", "surrogate", None),  # no change
        (None, "surrogate", None),  # a first SET is not a transition
    ],
)
def test_a_transition_routes_to_the_side_it_added(
    prev: str | None, new: str, expected: str | None
) -> None:
    # §4.7: the doctor who must look at her is the one whose component is NEW.
    assert duty_for_transition(prev, new) == expected


def test_an_unknown_program_string_routes_nowhere() -> None:
    # Tolerant, never a blind route: an unparseable pair adds no component.
    assert duty_for_transition("surrogate", "gibberish") is None


def test_duty_to_doctor_keys_are_exactly_the_link_duties() -> None:
    # The derivation `_DOCTOR_TO_DUTY = {doctor: duty for ...}` rides a
    # `type: ignore[misc]` because `DUTY_TO_DOCTOR` is typed `dict[str, ...]`.
    # This lock is the real no-drift proof behind that ignore: the map's keys
    # ARE the DoctorLinkDuty literals — no third duty, no misspelling.
    assert set(DUTY_TO_DOCTOR) == set(get_args(DoctorLinkDuty.__value__))
