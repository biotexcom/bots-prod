"""f7 §4.9: the verdict-kind buttons are DEAD — the kind is classified from the
team's words alone. `ensure_verdict_keyboard` stays THE one derivation (G6) but
now ALWAYS returns the 📋 toggle only, whatever the round state, so a rebuilt or
swept topic can never resurrect kind buttons."""

from __future__ import annotations

from apps.doctor.features.board.render import ensure_verdict_keyboard
from apps.doctor.models.enums import ChosenKind, RoundKind
from apps.doctor.models.snapshot import CaseRound


def _round(chosen: ChosenKind | None = None) -> CaseRound:
    return CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=5, chosen_kind=chosen)


def _labels(kb) -> list[list[str]]:  # type: ignore[no-untyped-def]
    return [[b.text for b in row] for row in kb.inline_keyboard]


def test_undecided_round_shows_only_the_list_toggle() -> None:
    # RED against ф5 code (the four kind buttons died with f7).
    kb = ensure_verdict_keyboard(case_id=11, rnd=_round(), committed=False)
    assert _labels(kb) == [["📋 Список"]]


def test_committed_round_shows_only_the_list_toggle() -> None:
    kb = ensure_verdict_keyboard(case_id=11, rnd=_round(), committed=True)
    assert _labels(kb) == [["📋 Список"]]


def test_legacy_chosen_kind_round_shows_only_the_list_toggle() -> None:
    # Persisted snapshots may still carry chosen_kind (read-both, database.md
    # §19) — the keyboard no longer branches on it.
    kb = ensure_verdict_keyboard(
        case_id=11, rnd=_round(ChosenKind.REJECTED), committed=False
    )
    assert _labels(kb) == [["📋 Список"]]


def test_a_case_without_a_round_shows_only_the_list_toggle() -> None:
    kb = ensure_verdict_keyboard(case_id=11, rnd=None, committed=False)
    assert _labels(kb) == [["📋 Список"]]
