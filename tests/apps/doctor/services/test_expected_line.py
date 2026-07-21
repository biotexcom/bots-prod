"""ф6 T14 — the doctor ОЖИДАЕТСЯ composer: a one-line «what we're waiting for»
summary from the round/kind and the girl's remaining doctor-plan steps (the f7
observer killed the tapped-pending branch with the buttons)."""

from __future__ import annotations

from apps.doctor.models.enums import ChosenKind, RoundKind
from apps.doctor.models.snapshot import CaseRound, DoctorCaseSnapshot
from apps.doctor.services.expected_line import build_expected_line


def _snap(*rounds: CaseRound) -> DoctorCaseSnapshot:
    return DoctorCaseSnapshot(rounds=list(rounds))


def test_legacy_chosen_kind_falls_to_the_default_waiting_line() -> None:
    # f7 §4.9: the tapped-pending branch died with the buttons — a persisted
    # chosen_kind no longer changes the line.
    snap = _snap(
        CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=10),
        CaseRound(
            no=2,
            kind=RoundKind.SECONDARY,
            send_id=20,
            chosen_kind=ChosenKind.APPROVED_WITH_PLAN,
        ),
    )
    assert build_expected_line(snapshot=snap, plan_remaining_ru=()) == (
        "ОЖИДАЕТСЯ: раунд 2 (secondary) · ждём вердикт"
    )


def test_remaining_plan_steps_join_the_line() -> None:
    snap = _snap(CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=10))
    line = build_expected_line(
        snapshot=snap, plan_remaining_ru=("🧪 сдать кровь", "🤒 пропить железо")
    )
    assert line == (
        "ОЖИДАЕТСЯ: раунд 1 (primary) · "
        "по плану ещё: 🧪 сдать кровь · 🤒 пропить железо"
    )


def test_waiting_for_verdict_when_nothing_pending() -> None:
    snap = _snap(CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=10))
    assert build_expected_line(snapshot=snap, plan_remaining_ru=()) == (
        "ОЖИДАЕТСЯ: раунд 1 (primary) · ждём вердикт"
    )


def test_empty_snapshot_and_no_plan_yields_no_line() -> None:
    assert build_expected_line(snapshot=_snap(), plan_remaining_ru=()) == ""


def test_open_question_without_rounds_waits_for_the_ruling() -> None:
    # f9 §4.4: a question-born case has no round to wait on — the line names
    # the open question instead of falling silent.
    line = build_expected_line(
        snapshot=DoctorCaseSnapshot(), plan_remaining_ru=(), open_question=True
    )
    assert line == "ОЖИДАЕТСЯ: решение врача по открытому вопросу"


def test_no_rounds_and_no_question_stays_empty() -> None:
    assert build_expected_line(snapshot=DoctorCaseSnapshot()) == ""
