"""ф4: the conveyor blue 🥼 «ждём заключение» line on the doctor track lines."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (
    build_doctor_1st_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (
    build_doctor_2nd_lines,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from apps.potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd
from apps.potential.services.track_state.verdict_plan import PlanStep, VerdictPlanState
from libs.core.i18n import _lang_var

_TODAY = date(2026, 7, 15)


def _plan_step(order: int, step: str, doctor: str, text_ru: str) -> PlanStep:
    return PlanStep(
        order=order,
        step=step,  # type: ignore[arg-type]
        text_ru=text_ru,
        text_uz="",
        closing=False,
        doctor=doctor,  # type: ignore[arg-type]
        verdict_event_id=3,
        started=False,
        done=False,
    )


def _verdict_ev(duty: str, kind: str, motivation: str) -> CandidateEvent:
    from datetime import UTC, datetime

    return CandidateEvent(
        id=1,
        contact_id=1,
        event_type=EventType.DOCTOR_VERDICT,
        payload={"duty": duty, "kind": kind, "motivation": motivation},
        created_at=datetime(2026, 7, 15, tzinfo=UTC),
        created_by=None,
    )


def _d1(sent_on: date) -> Doctor1stState:
    return Doctor1stState(
        kind=TrackBStageKind.ACTIVE,
        awaiting_conclusion=True,
        sent_on=sent_on,
        send_id=10,
    )


def test_doctor_1st_blue_line_today() -> None:
    lines = build_doctor_1st_lines(_d1(_TODAY), TreatmentState(), today=_TODAY)
    assert len(lines) == 1
    assert lines[0].text.startswith("🔵 🥼 ")
    assert "ждём заключение" in lines[0].text
    assert "дн." not in lines[0].text  # no day counter on dispatch day


def test_doctor_1st_blue_line_with_day_counter() -> None:
    lines = build_doctor_1st_lines(
        _d1(date(2026, 7, 13)), TreatmentState(), today=_TODAY
    )
    assert "ждём заключение 2 дн." in lines[0].text


def test_doctor_2nd_blue_line_double_smock() -> None:
    state = Doctor2ndState(
        kind=TrackBStageKind.ACTIVE,
        awaiting_conclusion=True,
        sent_on=_TODAY,
        send_id=7,
    )
    lines = build_doctor_2nd_lines(state, today=_TODAY)
    assert lines[0].text.startswith("🔵 🥼🥼 ")


def test_doctor_1st_blue_line_uz_branch() -> None:
    _lang_var.set("uz")
    try:
        lines = build_doctor_1st_lines(_d1(_TODAY), TreatmentState(), today=_TODAY)
        assert "xulosani kutyapmiz" in lines[0].text
    finally:
        _lang_var.set("ru")


def test_legacy_active_scheduled_line_unchanged() -> None:
    # A legacy scheduled (non-conveyor) doctor_1st still renders its 🥼 date line.
    legacy = Doctor1stState(
        kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 7, 20)
    )
    lines = build_doctor_1st_lines(legacy, TreatmentState(), today=_TODAY)
    assert lines and "ждём заключение" not in lines[0].text


# ---- ф6 T2: plan hint on conveyor closes + red reason on rejects ----


def test_conveyor_cure_first_close_shows_remaining_plan() -> None:
    state = Doctor1stState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        verdict="cure_first",
        closed_at=date(2026, 7, 14),
        closed_event_id=5,
    )
    plan = VerdictPlanState(
        steps=(_plan_step(1, "analyses", "doctor_1st", "пересдать мазок."),)
    )
    lines = build_doctor_1st_lines(state, TreatmentState(), today=_TODAY, plan=plan)
    assert lines[0].text.startswith("🟢 🥼")
    assert "<b>Сначала лечение</b>" in lines[0].text
    assert lines[0].full_ru == "🧪 Пересдать: пересдать мазок."


def test_conveyor_cure_first_plan_suppressed_when_both_remaining() -> None:
    """F2-59: the label stays even when the merged plan moves to the other line."""
    # Post-work (double-render): when BOTH doctors have remaining steps,
    # the MERGED plan rides the DOCTOR_2ND line — the DOCTOR_1ST line must
    # NOT also print its own steps (else a step shows twice).
    state = Doctor1stState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        verdict="cure_first",
        closed_at=date(2026, 7, 14),
        closed_event_id=5,
    )
    plan = VerdictPlanState(
        steps=(_plan_step(1, "analyses", "doctor_1st", "пересдать мазок."),)
    )
    lines = build_doctor_1st_lines(
        state, TreatmentState(), today=_TODAY, plan=plan, both_remaining=True
    )
    assert lines[0].text.startswith("🟢 🥼")
    assert "<b>Сначала лечение</b>" in lines[0].text
    assert lines[0].full_ru == ""


def test_conveyor_approved_close_empty_remaining_is_bare() -> None:
    state = Doctor1stState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        verdict="approved",
        closed_at=date(2026, 7, 14),
    )
    lines = build_doctor_1st_lines(
        state, TreatmentState(), today=_TODAY, plan=VerdictPlanState()
    )
    assert "<b>Подходит</b>" in lines[0].text
    assert lines[0].full_ru == ""


def test_legacy_ok_close_never_shows_plan_hint() -> None:
    state = Doctor1stState(
        kind=TrackBStageKind.CLOSED_SUCCESS, verdict="ok", closed_at=date(2026, 7, 14)
    )
    plan = VerdictPlanState(
        steps=(_plan_step(1, "analyses", "doctor_1st", "пересдать мазок."),)
    )
    lines = build_doctor_1st_lines(state, TreatmentState(), today=_TODAY, plan=plan)
    assert "<b>Подходит и досдача</b>" in lines[0].text
    assert lines[0].full_ru == ""


def test_cure_first_line_not_hidden_under_active_treatment() -> None:
    state = Doctor1stState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        verdict="cure_first",
        closed_at=date(2026, 7, 14),
    )
    active = TreatmentState(
        kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 8, 1)
    )
    lines = build_doctor_1st_lines(state, active, today=_TODAY, plan=VerdictPlanState())
    assert lines  # conveyor cure_first NEVER hides (only legacy treatment_needed does)


def test_conveyor_d1_reject_fold_bakes_the_bare_reason() -> None:
    """Change 16 item 6: the fold stores the doctor's words ALONE — the `🔴 `
    prefix moved out, the render opens the accordion with «Не подходит»."""
    state = compute_doctor_1st(
        [_verdict_ev("surrogate_verdict", "rejected", "низкий АМГ")], now=_TODAY
    )
    assert state.full_ru == "низкий АМГ"


def test_conveyor_d2_reject_fold_bakes_the_bare_reason() -> None:
    """Change 16 item 6 — the doctor-1 twin's read."""
    state = compute_doctor_2nd(
        [_verdict_ev("donor_verdict", "rejected", "на донора не подходит")],
        now=_TODAY,
    )
    assert state.donor_full_ru == "на донора не подходит"


def test_doctor_2nd_close_merges_both_plans_by_type_when_both_remaining() -> None:
    state = Doctor2ndState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        verdict="cure_first",
        closed_at=date(2026, 7, 14),
    )
    plan = VerdictPlanState(
        steps=(
            _plan_step(1, "treatment", "doctor_1st", "железо."),
            _plan_step(1, "analyses", "doctor_2nd", "мазок."),
        )
    )
    lines = build_doctor_2nd_lines(state, today=_TODAY, plan=plan, both_remaining=True)
    # fix-4 F2-08: BOTH doctors' steps merge here, one icon per TYPE and no
    # «1-й врач / 2-й врач» labels — attribution moved into the brain.
    assert "<b>Сначала лечение</b>" in lines[0].text
    assert lines[0].full_ru == "🤒 железо.\n\n🧪 После лечения пересдать: мазок."
