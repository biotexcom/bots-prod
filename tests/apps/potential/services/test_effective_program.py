"""Effective-program donor branch (B5) — services-layer core + header label."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from apps.potential.features.potential_pipeline.render.header import _program_label
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.effective_program import (
    compute_effective_program,
    is_donor_rejected,
    is_surrogate_rejected,
    latest_doctor_program_switch,
    latest_donor_verdict,
    latest_surrogate_verdict,
)
from libs.core.i18n import _lang_var


def _donor_verdict(verdict: str, *, id_: int = 1) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=EventType.ANALYSIS_DONOR_RESULT,
        payload={"verdict": verdict},
        created_at=datetime(2026, 5, 20, tzinfo=UTC),
        created_by=42,
    )


def _conveyor_donor_verdict(kind: str, *, id_: int = 1) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=EventType.DOCTOR_VERDICT,
        payload={"duty": "donor_verdict", "kind": kind},
        created_at=datetime(2026, 5, 20, tzinfo=UTC),
        created_by=42,
    )


def test_conveyor_d2_reject_downgrades_effective_program() -> None:
    # ф6 T4 (Clarify 2): the conveyor DOCTOR_VERDICT is the donor verdict too —
    # a rejected donor_verdict downgrades surrogate_donor → surrogate.
    ev = _conveyor_donor_verdict("rejected")
    assert is_donor_rejected([ev]) is True
    assert compute_effective_program("surrogate_donor", [ev]) == "surrogate"


def test_conveyor_d2_approved_keeps_program() -> None:
    ev = _conveyor_donor_verdict("approved")
    assert is_donor_rejected([ev]) is False
    assert compute_effective_program("surrogate_donor", [ev]) == "surrogate_donor"


@pytest.mark.parametrize(
    ("program", "verdict", "expected"),
    [
        ("surrogate", None, "surrogate"),
        ("surrogate", "rejected", "surrogate"),  # non-donor: verdict ignored
        ("surrogate_donor", None, "surrogate_donor"),
        ("surrogate_donor", "ok", "surrogate_donor"),
        ("surrogate_donor", "rejected", "surrogate"),
        ("donor", None, "donor"),
        ("donor", "ok", "donor"),  # B5: approval keeps a pure Донор
        ("donor", "rejected", "surrogate"),  # B5: rejection ALWAYS → Сурмама
        (None, "rejected", None),
    ],
)
def test_compute_effective_program(
    program: str | None, verdict: str | None, expected: str | None
) -> None:
    events = [_donor_verdict(verdict)] if verdict else []
    assert compute_effective_program(program, events) == expected


def test_latest_donor_verdict_picks_last() -> None:
    events = [_donor_verdict("ok", id_=1), _donor_verdict("rejected", id_=2)]
    assert latest_donor_verdict(events) == "rejected"


def test_header_label_donor_ru() -> None:
    _lang_var.set("ru")
    assert _program_label("donor") == "Донор"


def test_header_label_donor_uz() -> None:
    token = _lang_var.set("uz")
    try:
        assert _program_label("donor") == "Donor"
    finally:
        _lang_var.reset(token)


# ---- primary-and-transition T7: the surrogate twin (§4.5) -------------------


def _surrogate_verdict(kind: str, *, id_: int = 1) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=EventType.DOCTOR_VERDICT,
        payload={"duty": "surrogate_verdict", "kind": kind},
        created_at=datetime(2026, 5, 20, tzinfo=UTC),
        created_by=42,
    )


def _legacy_surrogate_result(verdict: str, *, id_: int = 1) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=EventType.ANALYSIS_RESULT,
        payload={"verdict": verdict},
        created_at=datetime(2026, 5, 20, tzinfo=UTC),
        created_by=42,
    )


def test_a_legacy_surrogate_rejection_is_a_standing_block() -> None:
    assert is_surrogate_rejected([_legacy_surrogate_result("rejected")]) is True


def test_a_conveyor_surrogate_rejection_is_a_standing_block() -> None:
    assert is_surrogate_rejected([_surrogate_verdict("rejected")]) is True


def test_a_later_approval_lifts_the_surrogate_block() -> None:
    # §4.5 / grill G4: latest-wins — the doctor's own newer ruling is the ONLY
    # way back, and it must actually work (an unliftable block is a bug).
    events = [
        _surrogate_verdict("rejected", id_=1),
        _surrogate_verdict("approved", id_=2),
    ]

    assert is_surrogate_rejected(events) is False
    assert latest_surrogate_verdict(events) == "approved"


def test_a_donor_rejection_is_not_a_surrogate_block() -> None:
    assert is_surrogate_rejected([_conveyor_donor_verdict("rejected")]) is False


def test_no_verdicts_means_no_surrogate_block() -> None:
    assert is_surrogate_rejected([]) is False
    assert latest_surrogate_verdict([]) is None


# --- latest_doctor_program_switch — the §4.7 order-context lookup ------------


def _switch(
    id_: int, *, decided_by: str, program: str = "surrogate_donor"
) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=EventType.PROGRAM_SWITCHED,
        payload={
            "decided_by": decided_by,
            "prev_program": "surrogate",
            "program": program,
        },
        created_at=datetime(2026, 5, 20, tzinfo=UTC),
        created_by=42,
    )


def _reset(id_: int) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_at=datetime(2026, 5, 20, tzinfo=UTC),
        created_by=42,
    )


def test_the_latest_doctor_switch_wins() -> None:
    found = latest_doctor_program_switch(
        [
            _switch(1, decided_by="doctor", program="donor"),
            _switch(2, decided_by="doctor", program="surrogate_donor"),
        ]
    )
    assert found is not None
    assert found.program == "surrogate_donor"


def test_a_manager_decided_switch_is_not_an_order() -> None:
    assert latest_doctor_program_switch([_switch(1, decided_by="manager")]) is None


def test_a_previous_cycles_switch_is_not_this_cycles_order() -> None:
    # The §4.7 stamp routes a round to the doctor who ordered IT. A transition
    # the doctor ordered in a PREVIOUS cycle did not order this cycle's top-up —
    # after re-entry the lookup must reset exactly as `compute_primaries` does,
    # so the stamp falls back to today's program routing.
    assert (
        latest_doctor_program_switch([_switch(1, decided_by="doctor"), _reset(2)])
        is None
    )


def test_a_switch_after_re_entry_still_orders() -> None:
    found = latest_doctor_program_switch([_reset(1), _switch(2, decided_by="doctor")])
    assert found is not None
    assert found.program == "surrogate_donor"
