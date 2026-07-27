"""ф6 T4 — ConduitGates: the ONE computed ДИФ/Вылет gate (§4.3-G, §4.4-1/4)."""

from __future__ import annotations

import inspect
from datetime import UTC, datetime
from typing import Any

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.program_age_block import (
    AgeSource,
    ConduitGates,
    ProgramAgeBlock,
    compute_conduit_gates,
    donor_switch_after_reject,
)

_CN = TrackBStageKind.CLOSED_NEGATIVE
_CS = TrackBStageKind.CLOSED_SUCCESS
_ACT = TrackBStageKind.ACTIVE


def _block(*, dif_blocked: bool) -> ProgramAgeBlock:
    return ProgramAgeBlock(
        age=30,
        source=AgeSource.PASSPORT,
        full_stop=False,
        soft_age_warning=False,
        donor_blocked_by=None,
        dif_blocked_by_program=dif_blocked,
    )


def _d1(
    *,
    kind: TrackBStageKind = TrackBStageKind.EMPTY,
    verdict: str | None = None,
    awaiting: bool = False,
    closed_event_id: int = 0,
) -> Doctor1stState:
    return Doctor1stState(
        kind=kind,
        verdict=verdict,
        awaiting_conclusion=awaiting,
        closed_event_id=closed_event_id,
    )


def _d2(
    *,
    kind: TrackBStageKind = TrackBStageKind.EMPTY,
    verdict: str | None = None,
    awaiting: bool = False,
    closed_event_id: int = 0,
) -> Doctor2ndState:
    return Doctor2ndState(
        kind=kind,
        verdict=verdict,
        awaiting_conclusion=awaiting,
        closed_event_id=closed_event_id,
    )


def _gates(
    program: str,
    d1: Doctor1stState,
    d2: Doctor2ndState,
    *,
    dif_blocked: bool = False,
    switch: bool = False,
    surrogate_denied_pre_entry: bool = False,
    donor_closed: bool = False,
) -> ConduitGates:
    return compute_conduit_gates(
        age_block=_block(dif_blocked=dif_blocked),
        effective_program=program,
        doctor_1st=d1,
        doctor_2nd=d2,
        program_switched_to_donor_after_reject=switch,
        surrogate_denied_pre_entry=surrogate_denied_pre_entry,
        donor_closed=donor_closed,
    )


# ---- arming (variant А): no doctor history → today's behaviour (open) ----


def test_no_doctor_history_pure_surrogate_both_open() -> None:
    g = _gates("surrogate", _d1(), _d2())
    assert g.dif_cause is None and g.flight_cause is None and g.full_stop is False


# ---- pure surrogate: ДИФ == Вылет chain ----


def test_pure_surrogate_verdict_pending() -> None:
    g = _gates("surrogate", _d1(kind=_ACT, awaiting=True), _d2())
    assert g.dif_cause == "verdict_pending" and g.flight_cause == "verdict_pending"


def test_preliminary_approval_keeps_both_gates_closed() -> None:
    """fix-4 F2-67/F2-68 §7: «предварительно подходит» exists ONLY while the
    panel is incomplete. Unmapped it would read as «no doctor history» and open
    both gates — the one outcome the state is meant to prevent."""
    g = _gates("surrogate", _d1(kind=_CS, verdict="preliminary_approved"), _d2())
    assert g.dif_cause == "verdict_pending"
    assert g.flight_cause == "verdict_pending"
    assert g.full_stop is False


def test_pure_surrogate_cure_first_conveyor() -> None:
    g = _gates("surrogate", _d1(kind=_CS, verdict="cure_first"), _d2())
    assert g.dif_cause == "cure_first" and g.flight_cause == "cure_first"


def test_pure_surrogate_cure_first_legacy_treatment_needed() -> None:
    g = _gates("surrogate", _d1(kind=_CS, verdict="treatment_needed"), _d2())
    assert g.dif_cause == "cure_first" and g.flight_cause == "cure_first"


def test_pure_surrogate_approved_opens() -> None:
    g = _gates("surrogate", _d1(kind=_CS, verdict="approved"), _d2())
    assert g.dif_cause is None and g.flight_cause is None


def test_pure_surrogate_reject_full_stop() -> None:
    g = _gates("surrogate", _d1(kind=_CN, verdict="rejected"), _d2())
    assert g.full_stop is True
    assert g.dif_cause == "rejected_stop" and g.flight_cause == "rejected_stop"


# ---- pure donor: ДИФ program-red always; Вылет gated on d2 ----


def test_pure_donor_dif_program_red_always() -> None:
    g = _gates("donor", _d1(), _d2(), dif_blocked=True)
    assert g.dif_cause == "donor_program"


def test_pure_donor_flight_pending() -> None:
    g = _gates("donor", _d1(), _d2(kind=_ACT, awaiting=True), dif_blocked=True)
    assert g.flight_cause == "verdict_pending"


def test_pure_donor_flight_opens_on_d2_approved() -> None:
    g = _gates("donor", _d1(), _d2(kind=_CS, verdict="approved"), dif_blocked=True)
    assert g.flight_cause is None


def test_pure_donor_d2_reject_not_full_stop() -> None:
    # f7 T14 bug #3: a pure-donor d2 reject closes the flight with the HONEST
    # cause — "doctor2_pending" was a lie the popup repeated.
    g = _gates("donor", _d1(), _d2(kind=_CN, verdict="rejected"), dif_blocked=True)
    assert g.full_stop is False
    assert g.flight_cause == "doctor2_rejected"


# ---- surrogate_donor: Вылет both_doctors ----


def test_surrogate_donor_dif_program_red_always() -> None:
    g = _gates(
        "surrogate_donor", _d1(kind=_ACT, awaiting=True), _d2(), dif_blocked=True
    )
    assert g.dif_cause == "surrogate_donor_program"


def test_surrogate_donor_flight_both_doctors_until_both_approve() -> None:
    g = _gates(
        "surrogate_donor",
        _d1(kind=_CS, verdict="approved", closed_event_id=5),
        _d2(kind=_ACT, awaiting=True),
        dif_blocked=True,
    )
    assert g.flight_cause == "both_doctors"


def test_surrogate_donor_flight_opens_when_both_approve() -> None:
    g = _gates(
        "surrogate_donor",
        _d1(kind=_CS, verdict="approved", closed_event_id=5),
        _d2(kind=_CS, verdict="approved", closed_event_id=6),
        dif_blocked=True,
    )
    assert g.flight_cause is None


def test_surrogate_donor_rare_chain_no_longer_opens_the_flight() -> None:
    """fix-5 INVERSION of the §4.4-1 rare chain — F2-67 «УПРОЩЕНИЕ», kept by
    F2-68 case-4.

    A d2 «лечение» followed by a LATER d1 «добро» used to open the flight; it no
    longer does. Only BOTH doctors finally green opens it (clarify C2 — the
    CHAIN retires, the GATE stays). Used to assert `flight_cause is None`."""
    g = _gates(
        "surrogate_donor",
        _d1(kind=_CS, verdict="approved", closed_event_id=9),
        _d2(kind=_CS, verdict="cure_first", closed_event_id=6),
        dif_blocked=True,
    )
    assert g.flight_cause == "both_doctors"


def test_surrogate_donor_rare_chain_not_yet_when_d1_before_d2() -> None:
    g = _gates(
        "surrogate_donor",
        _d1(kind=_CS, verdict="approved", closed_event_id=4),
        _d2(kind=_CS, verdict="cure_first", closed_event_id=6),
        dif_blocked=True,
    )
    assert g.flight_cause == "both_doctors"


# ---- full_stop with / without the donor switch ----


def test_full_stop_lifted_by_donor_switch() -> None:
    g = _gates(
        "donor",  # switched to donor
        _d1(kind=_CN, verdict="rejected"),
        _d2(kind=_ACT, awaiting=True),
        dif_blocked=True,
        switch=True,
    )
    assert g.full_stop is False


def test_full_stop_returns_when_d2_rejects_on_branch() -> None:
    g = _gates(
        "surrogate",
        _d1(kind=_CN, verdict="rejected"),
        _d2(kind=_CN, verdict="rejected"),
        switch=True,
    )
    assert g.full_stop is True


# ---- helpers + invariants ----


def _ev(eid: int, etype: str, payload: dict[str, Any]) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=1,
        event_type=EventType(etype),
        payload=payload,
        created_at=datetime(2026, 7, 15, tzinfo=UTC),
        created_by=None,
    )


def test_donor_switch_after_reject_true_when_switch_follows_reject() -> None:
    events = [
        _ev(1, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "rejected"}),
        _ev(2, "program_switched", {"program": "donor", "decided_by": "doctor"}),
    ]
    assert donor_switch_after_reject(events) is True


def test_donor_switch_after_reject_false_when_switch_precedes_reject() -> None:
    events = [
        _ev(1, "program_switched", {"program": "donor", "decided_by": "doctor"}),
        _ev(2, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "rejected"}),
    ]
    assert donor_switch_after_reject(events) is False


def test_gate_never_reads_raw_events() -> None:
    # §5-G7: the pure gate takes folded states only — no event/EventType reads.
    src = inspect.getsource(compute_conduit_gates)
    assert "EventType" not in src
    assert "candidate_events" not in src


# ---- f9 §4.7: the pre-entry closures reach the gates ----


def test_surrogate_pre_entry_deny_reddens_dif_and_leaves_analyses_alive() -> None:
    # DIF is a surrogate-only step; the donor workup is still possible, so the
    # flight chain is deliberately NOT extended (clarify 10).
    g = _gates("surrogate", _d1(), _d2(), surrogate_denied_pre_entry=True)
    assert g.dif_cause == "surrogate_pre_entry"
    assert g.full_stop is False
    assert g.flight_cause is None


def test_both_programs_closed_pre_entry_is_a_full_stop_with_its_own_cause() -> None:
    g = _gates(
        "surrogate", _d1(), _d2(), surrogate_denied_pre_entry=True, donor_closed=True
    )
    assert g.full_stop is True
    assert g.dif_cause == "pre_entry_stop"
    assert g.flight_cause == "pre_entry_stop"


def test_a_real_d1_reject_keeps_the_shipped_rejected_stop_cause() -> None:
    # The pre-entry stop never masks a REAL reject (its popup differs).
    g = _gates(
        "surrogate",
        _d1(kind=_CN, verdict="rejected"),
        _d2(),
        surrogate_denied_pre_entry=True,
        donor_closed=True,
    )
    assert g.full_stop is True
    assert g.dif_cause == "rejected_stop"


def test_a_donor_close_alone_never_reddens_dif_pre_entry() -> None:
    g = _gates("surrogate", _d1(), _d2(), donor_closed=True)
    assert g.dif_cause is None
    assert g.full_stop is False
