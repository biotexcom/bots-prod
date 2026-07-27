"""ф5 verdict vocabulary — the shared seam enums + frozen fact shapes."""

from dataclasses import FrozenInstanceError

import pytest

from libs.doctor_link import (
    CaseBrainFacts,
    DoctorVerdictKind,
    DoctorVerdictRecord,
    PreEntryRuling,
    VerdictPlanStep,
)


def test_doctor_verdict_kind_is_the_event_vocabulary() -> None:
    assert DoctorVerdictKind("approved") is DoctorVerdictKind.APPROVED
    assert DoctorVerdictKind("cure_first") is DoctorVerdictKind.CURE_FIRST
    assert DoctorVerdictKind("rejected") is DoctorVerdictKind.REJECTED
    # fix-4 F2-67: the 4th kind — she fits on an INCOMPLETE panel.
    assert (
        DoctorVerdictKind("preliminary_approved")
        is DoctorVerdictKind.PRELIMINARY_APPROVED
    )
    assert len(DoctorVerdictKind) == 4


def test_verdict_plan_step_is_frozen_with_slots() -> None:
    step = VerdictPlanStep(
        order=1,
        step="treatment",
        text_ru="Феррум Лек",
        text_uz="Ferrum Lek",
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
        history="HISTORY:\n…",
        donor_age_gate_open=True,
        age_line_ru="донор по возрасту: открыт (24)",
    )
    with pytest.raises(FrozenInstanceError):
        facts.history = "x"  # type: ignore[misc]


# ── the record refuses to exist in a void state (the backstop under the tool) ──


def _record(**over: object) -> DoctorVerdictRecord:
    base: dict[str, object] = {
        "contact_id": 1,
        "case_id": 2,
        "doctor_id": 3,
        "round_no": 1,
        "program": "surrogate",
        "duty": "surrogate_verdict",
        "kind": DoctorVerdictKind.APPROVED,
        "motivation": "гемоглобин в норме",
        "reason_code": "other",
        "evidence_file_ids": ["f-1"],
        "evidence_file_nos": [1],
        "plan": [],
        "clinician_id": 10,
        "clinician_kind": "doctor",
        "created_by": 500,
    }
    return DoctorVerdictRecord(**{**base, **over})  # type: ignore[arg-type]


def test_a_valid_record_constructs() -> None:
    assert _record().motivation == "гемоглобин в норме"


def test_approved_constructs_with_empty_motivation_and_evidence() -> None:
    # Policy B (f7): approved/cure_first record as voiced — both may be empty.
    record = _record(motivation="", evidence_file_nos=[], evidence_file_ids=[])
    assert record.motivation == ""


@pytest.mark.parametrize(
    ("over", "match"),
    [
        # Policy B (f7, owner Q3): motivation/evidence are mandatory ONLY on
        # a rejected verdict.
        ({"kind": DoctorVerdictKind.REJECTED, "motivation": "   "}, "motivation"),
        (
            {
                "kind": DoctorVerdictKind.REJECTED,
                "evidence_file_nos": [],
                "evidence_file_ids": [],
            },
            "evidence",
        ),
        # The ids↔nos match is enforced whenever non-empty, on EVERY kind.
        ({"evidence_file_ids": ["f-1", "f-2"]}, "exactly one file_id"),
        (
            {"kind": DoctorVerdictKind.CURE_FIRST, "plan": []},
            "closing step",
        ),
        # fix-4 F2-68 §7: a preliminary verdict IS the analyses it still owes.
        (
            {"kind": DoctorVerdictKind.PRELIMINARY_APPROVED, "plan": []},
            "analyses step",
        ),
        # fix-4 plan Clarify #4 (post-work backstop): preliminary ALWAYS
        # carries the composed intro — a plan step cannot derive it.
        (
            {
                "kind": DoctorVerdictKind.PRELIMINARY_APPROVED,
                "plan": [
                    VerdictPlanStep(
                        order=1,
                        step="analyses",
                        text_ru="Досдать ОАК",
                        text_uz="OAK topshirish",
                        closing=False,
                    )
                ],
            },
            "composed summary",
        ),
    ],
)
def test_a_void_verdict_cannot_be_constructed(
    over: dict[str, object], match: str
) -> None:
    """`record_response` refuses these first — but the RECORD is what crosses the
    seam into the girl's permanent history, and a second writer must not be able
    to store one the tool would have rejected."""
    with pytest.raises(ValueError, match=match):
        _record(**over)


def _ruling(**over: object) -> PreEntryRuling:
    base: dict[str, object] = {
        "contact_id": 1,
        "case_id": 11,
        "program": "surrogate",
        "answer": "yes",
        "when_date": None,
        "condition": None,
        "motivation": None,
        "note": None,
        "full_ru": "Вопрос: … / Ответ: можно",
        "full_uz": "Savol: … / Javob: mumkin",
        "clinician_id": 10,
        "clinician_kind": "doctor",
        "group_key": None,
        "created_by": 500,
        "dialog_id": None,
    }
    return PreEntryRuling(**{**base, **over})  # type: ignore[arg-type]


def test_a_pre_entry_allow_records_without_a_motivation() -> None:
    # C3a: an allow is provisional — recorded as voiced.
    assert _ruling().motivation is None


def test_a_reasonless_pre_entry_deny_cannot_be_constructed() -> None:
    """The tool refuses this first ("ask why, once") — `__post_init__` is the
    backstop making a second writer physically unable to store it (the
    `DoctorVerdictRecord` split, applied to the f9 ruling)."""
    with pytest.raises(ValueError, match="motivation"):
        _ruling(answer="no", motivation=None)
    with pytest.raises(ValueError, match="motivation"):
        _ruling(answer="no", motivation="   ")
