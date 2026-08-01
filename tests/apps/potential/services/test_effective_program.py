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
