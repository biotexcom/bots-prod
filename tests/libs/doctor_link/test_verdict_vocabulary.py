"""ф5 verdict vocabulary — the shared seam enums + frozen fact shapes."""

from dataclasses import FrozenInstanceError

import pytest

from libs.doctor_link import CaseBrainFacts, DoctorVerdictKind, VerdictPlanStep


def test_doctor_verdict_kind_is_the_3_valued_event_vocabulary() -> None:
    assert DoctorVerdictKind("approved") is DoctorVerdictKind.APPROVED
    assert DoctorVerdictKind("cure_first") is DoctorVerdictKind.CURE_FIRST
    assert DoctorVerdictKind("rejected") is DoctorVerdictKind.REJECTED
    assert len(DoctorVerdictKind) == 3


def test_verdict_plan_step_is_frozen_with_slots() -> None:
    step = VerdictPlanStep(
        order=1, step="treatment", text_ru="Феррум Лек", text_uz="Ferrum Lek",
        closing=False,
    )
    with pytest.raises(FrozenInstanceError):
        step.order = 2  # type: ignore[misc]
    assert not hasattr(step, "__dict__")
    assert step.drug is None
    assert step.dose is None
    assert step.duration is None


def test_case_brain_facts_is_frozen() -> None:
    facts = CaseBrainFacts(
        history="HISTORY:\n…", donor_age_gate_open=True,
        age_line_ru="донор по возрасту: открыт (24)",
    )
    with pytest.raises(FrozenInstanceError):
        facts.history = "x"  # type: ignore[misc]
