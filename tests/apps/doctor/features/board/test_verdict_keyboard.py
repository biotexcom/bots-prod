"""ф5 §4.7 / G6: `ensure_verdict_keyboard` is THE one derivation of the topic
card's keyboard — the tap handlers, the first anchor post and the post-sweep
rebuild all go through it, so a swept topic can never resurrect kind buttons on
a case that is already decided."""

from __future__ import annotations

import pytest

from apps.doctor.features.board.callbacks import DoctorVerdictAction, DoctorVerdictCb
from apps.doctor.features.board.render import ensure_verdict_keyboard, kind_for_choice
from apps.doctor.models.enums import ChosenKind, RoundKind
from apps.doctor.models.snapshot import CaseRound
from libs.doctor_link import DoctorVerdictKind


def _round(chosen: ChosenKind | None = None) -> CaseRound:
    return CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=5, chosen_kind=chosen)


def _labels(kb) -> list[list[str]]:  # type: ignore[no-untyped-def]
    return [[b.text for b in row] for row in kb.inline_keyboard]


def test_state_1_offers_the_four_kinds() -> None:
    kb = ensure_verdict_keyboard(case_id=11, rnd=_round(), committed=False)
    assert _labels(kb) == [
        ["📋 Список"],
        ["🟢 Подходит", "🟢🤒 Подходит, лечение"],
        ["🤒 Лечение", "🔴 Не подходит"],
    ]


def test_state_2_asks_to_confirm_the_tapped_kind_by_name() -> None:
    kb = ensure_verdict_keyboard(
        case_id=11,
        rnd=_round(),
        committed=False,
        pending_choice=ChosenKind.CURE_FIRST,
    )
    assert _labels(kb) == [["📋 Список"], ["✅ Да, лечение", "◀ Нет"]]


def test_state_3_collapses_after_the_kind_is_chosen() -> None:
    kb = ensure_verdict_keyboard(
        case_id=11, rnd=_round(ChosenKind.REJECTED), committed=False
    )
    assert _labels(kb) == [["📋 Список"]]


def test_state_4_never_brings_the_kind_buttons_back() -> None:
    # A committed verdict — even a rebuilt topic with no chosen_kind on the round
    # (G6: the rebuild derives from the SAME function the taps use).
    kb = ensure_verdict_keyboard(case_id=11, rnd=_round(), committed=True)
    assert _labels(kb) == [["📋 Список"]]


def test_a_case_without_a_round_shows_the_kinds() -> None:
    kb = ensure_verdict_keyboard(case_id=11, rnd=None, committed=False)
    assert len(_labels(kb)) == 3


def test_kind_buttons_carry_the_case_id_and_fit_the_callback_budget() -> None:
    kb = ensure_verdict_keyboard(case_id=987_654, rnd=_round(), committed=False)
    packed = [
        b.callback_data
        for row in kb.inline_keyboard
        for b in row
        if b.callback_data is not None
    ]
    kinds = [p for p in packed if p.startswith("drv:")]
    assert len(kinds) == 4
    for raw in kinds:
        assert len(raw.encode()) <= 64  # handlers.md §15
        data = DoctorVerdictCb.unpack(raw)
        assert data.cid == 987_654
        assert data.act is DoctorVerdictAction.CHOOSE


@pytest.mark.parametrize(
    ("choice", "expected"),
    [
        (ChosenKind.APPROVED, DoctorVerdictKind.APPROVED),
        (ChosenKind.APPROVED_WITH_PLAN, DoctorVerdictKind.APPROVED),  # §4.7 merge
        (ChosenKind.CURE_FIRST, DoctorVerdictKind.CURE_FIRST),
        (ChosenKind.REJECTED, DoctorVerdictKind.REJECTED),
    ],
)
def test_kind_for_choice_merges_the_two_approvals(
    choice: ChosenKind, expected: DoctorVerdictKind
) -> None:
    assert kind_for_choice(choice) is expected
