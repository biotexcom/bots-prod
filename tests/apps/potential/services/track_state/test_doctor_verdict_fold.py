"""ф5 §4.9: the DOCTOR_VERDICT fold branch closes the blue conveyor wait —
latest-wins, Tashkent close date, bare 🟢/🔴 line (no expandable in ф5)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (
    build_doctor_1st_lines,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from apps.potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd

_NOW = date(2026, 7, 20)


def _ev(
    ev_id: int,
    event_type: EventType,
    payload: dict[str, Any],
    *,
    at: datetime | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=100,
        event_type=event_type,
        payload=payload,
        created_at=at or datetime(2026, 7, 14, 10, 0, tzinfo=UTC),
        created_by=0,
    )


def _dispatched(duty: str = "surrogate_verdict") -> CandidateEvent:
    return _ev(1, EventType.SENT_TO_DOCTOR, {"duty": duty, "send_id": 5})


def _verdict(
    ev_id: int,
    kind: str,
    *,
    duty: str = "surrogate_verdict",
    at: datetime | None = None,
    **payload: Any,
) -> CandidateEvent:
    return _ev(
        ev_id,
        EventType.DOCTOR_VERDICT,
        {"duty": duty, "kind": kind, "case_id": 11, "round_no": 1, **payload},
        at=at,
    )


def test_approved_closes_success_and_releases_the_seatbelt() -> None:
    # 21:30 UTC = next business day in Tashkent (UTC+5) — the fold-family rule.
    late = datetime(2026, 7, 14, 21, 30, tzinfo=UTC)
    state = compute_doctor_1st(
        [_dispatched(), _verdict(2, "approved", at=late)], now=_NOW
    )
    assert state.kind is TrackBStageKind.CLOSED_SUCCESS
    assert state.awaiting_conclusion is False  # pending_doctor_verdict releases
    assert state.closed_at == date(2026, 7, 15)
    assert state.verdict == "approved"
    assert state.closed_event_id == 2


def test_rejected_closes_negative_with_bare_line() -> None:
    state = compute_doctor_1st([_dispatched(), _verdict(2, "rejected")], now=_NOW)
    assert state.kind is TrackBStageKind.CLOSED_NEGATIVE
    assert state.verdict == "rejected"
    assert state.full_ru == ""  # bare line — no expandable in ф5


def test_cure_first_closes_success() -> None:
    state = compute_doctor_1st([_dispatched(), _verdict(2, "cure_first")], now=_NOW)
    assert state.kind is TrackBStageKind.CLOSED_SUCCESS
    assert state.verdict == "cure_first"


def test_preliminary_verdict_closes_success_not_unknown() -> None:
    """fix-4 F2-67: the guard tuples compare RAW STRINGS, so a new verdict kind
    type-checks fine and then pages `doctor_1st_unknown_verdict_ignored` on its
    first live use — leaving the girl's blue wait open forever."""
    from structlog.testing import capture_logs

    for fold, duty, event in (
        (compute_doctor_1st, "surrogate_verdict", "doctor_1st"),
        (compute_doctor_2nd, "donor_verdict", "doctor_2nd"),
    ):
        with capture_logs() as logs:
            state = fold(
                [
                    _dispatched(duty),
                    _verdict(2, "preliminary_approved", duty=duty),
                ],
                now=_NOW,
            )
        assert state.kind is TrackBStageKind.CLOSED_SUCCESS
        assert state.verdict == "preliminary_approved"
        assert not [e for e in logs if e["event"] == f"{event}_unknown_verdict_ignored"]


def test_every_verdict_kind_is_known_to_both_folds() -> None:
    """Drift-lock for the trap above: a kind added to the enum but not to a
    fold's guard tuple is invisible to mypy — this is what makes it visible."""
    from libs.doctor_link import DoctorVerdictKind

    for kind in DoctorVerdictKind:
        for fold, duty in (
            (compute_doctor_1st, "surrogate_verdict"),
            (compute_doctor_2nd, "donor_verdict"),
        ):
            state = fold(
                [_dispatched(duty), _verdict(2, kind.value, duty=duty)], now=_NOW
            )
            assert state.kind is not TrackBStageKind.ACTIVE, (
                f"the fold does not know `{kind.value}` — its blue wait never closes"
            )


def test_both_folds_carry_the_composed_summary() -> None:
    """F2-59 §2/§3: the brain composes a live human summary at the moment of the
    verdict; the manager's card and list show what was RECORDED (no second LLM
    turn on a redraw). It was written end to end and read by nobody."""
    for fold, duty in (
        (compute_doctor_1st, "surrogate_verdict"),
        (compute_doctor_2nd, "donor_verdict"),
    ):
        state = fold(
            [
                _dispatched(duty),
                _verdict(
                    2,
                    "approved",
                    duty=duty,
                    composed_ru="Подходит, замечаний нет.",
                    composed_uz="Mos keladi, e'tirozlar yo'q.",
                ),
            ],
            now=_NOW,
        )
        assert state.composed_ru == "Подходит, замечаний нет."
        assert state.composed_uz == "Mos keladi, e'tirozlar yo'q."


def test_a_legacy_verdict_carries_no_summary() -> None:
    state = compute_doctor_1st([_dispatched(), _verdict(2, "approved")], now=_NOW)
    assert state.composed_ru == ""
    assert state.composed_uz == ""


def test_bare_approved_renders_the_composed_summary() -> None:
    state = compute_doctor_1st(
        [
            _dispatched(),
            _verdict(
                2,
                "approved",
                composed_ru="Подходит, замечаний нет.",
                composed_uz="Mos keladi.",
            ),
        ],
        now=_NOW,
    )
    lines = build_doctor_1st_lines(state, TreatmentState(), _NOW)
    assert "Подходит, замечаний нет." in lines[0].full_ru
    assert "Mos keladi." in lines[0].full_uz


def test_a_legacy_verdict_without_a_summary_renders_byte_identically() -> None:
    state = compute_doctor_1st([_dispatched(), _verdict(2, "approved")], now=_NOW)
    lines = build_doctor_1st_lines(state, TreatmentState(), _NOW)
    assert (
        "<b>Подходит</b>" in lines[0].text and lines[0].full_ru == ""
    )  # F2-59: the accordion opens with the outcome label


def test_duty_mismatch_is_ignored_by_the_other_fold() -> None:
    events = [_dispatched("surrogate_verdict"), _verdict(2, "approved")]
    d2 = compute_doctor_2nd(events, now=_NOW)
    assert d2.kind is TrackBStageKind.EMPTY  # doctor-2 never saw her

    donor_events = [
        _dispatched("donor_verdict"),
        _verdict(2, "rejected", duty="donor_verdict"),
    ]
    d1 = compute_doctor_1st(donor_events, now=_NOW)
    assert d1.kind is TrackBStageKind.EMPTY
    d2b = compute_doctor_2nd(donor_events, now=_NOW)
    assert d2b.kind is TrackBStageKind.CLOSED_NEGATIVE
    assert d2b.verdict == "rejected"


def test_supersede_latest_wins() -> None:
    state = compute_doctor_1st(
        [_dispatched(), _verdict(2, "approved"), _verdict(3, "rejected")],
        now=_NOW,
    )
    assert state.kind is TrackBStageKind.CLOSED_NEGATIVE
    assert state.verdict == "rejected"
    assert state.closed_event_id == 3


def test_unknown_kind_is_ignored_with_warning() -> None:
    from structlog.testing import capture_logs

    with capture_logs() as logs:
        state = compute_doctor_1st([_dispatched(), _verdict(2, "maybe")], now=_NOW)
    assert state.kind is TrackBStageKind.ACTIVE  # still the blue wait
    assert state.awaiting_conclusion is True
    assert any(e["event"] == "doctor_1st_unknown_verdict_ignored" for e in logs)


def test_unknown_kind_is_ignored_by_the_second_fold_too() -> None:
    """fix-4 post-work coverage gap: the 2nd fold's guard tuple is the 1st's
    twin, but only the 1st ever saw a garbage string — a typo dropping a kind
    from ONLY the doctor_2nd tuple went uncaught."""
    from structlog.testing import capture_logs

    with capture_logs() as logs:
        state = compute_doctor_2nd(
            [_dispatched("donor_verdict"), _verdict(2, "maybe", duty="donor_verdict")],
            now=_NOW,
        )
    assert state.kind is TrackBStageKind.ACTIVE  # still the blue wait
    assert state.awaiting_conclusion is True
    assert any(e["event"] == "doctor_2nd_unknown_verdict_ignored" for e in logs)


def test_render_smoke_bare_green_and_red_lines() -> None:
    ok = compute_doctor_1st([_dispatched(), _verdict(2, "approved")], now=_NOW)
    lines = build_doctor_1st_lines(ok, TreatmentState(), _NOW)
    assert len(lines) == 1
    assert lines[0].text.startswith("🟢 🥼 <b>Подходит</b> ")
    assert (
        lines[0].full_ru == ""
    )  # F2-59: the accordion opens with the outcome label

    bad = compute_doctor_1st([_dispatched(), _verdict(2, "rejected")], now=_NOW)
    red = build_doctor_1st_lines(bad, TreatmentState(), _NOW)
    assert red[0].text.startswith("🔴 🥼 <b>Не подходит</b> ")
    # Change 16 item 6: a reasonless reject is its label alone, never an empty
    # accordion — every outcome names itself now, the rejection included.
    assert red[0].full_ru == ""


def test_cure_first_line_never_hides_under_active_treatment() -> None:
    # Clarify 14: the hide-rule keys on the LEGACY "treatment_needed" only —
    # a conveyor cure_first close keeps its bare line even during treatment.
    state = compute_doctor_1st([_dispatched(), _verdict(2, "cure_first")], now=_NOW)
    lines = build_doctor_1st_lines(
        state, TreatmentState(kind=TrackBStageKind.ACTIVE), _NOW
    )
    assert len(lines) == 1
    assert lines[0].text.startswith("🟢 🥼")
