"""fix-2 change 15 — the two doctor screens lose every button but ◀ Назад.

Owner 2026-07-29: «нигде из этих не будет кнопок кроме назад». The conveyor
already delivers the verdict, its kind, its motivation and the whole treatment
plan by itself, and dispatches her to the doctor automatically — the 🟢/🔴
buttons and both entry calendars were re-typing what now arrives on its own.
What the manager does on those screens is CORRESPONDENCE.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[7]
_HANDLERS = _ROOT / "apps/potential/features/potential_pipeline/handlers/track_b"
_RENDER = _ROOT / "apps/potential/features/potential_pipeline/render"

_DELETED = (
    _RENDER / "sub_doctor_1st.py",
    _RENDER / "sub_donor_verdict.py",
    _HANDLERS / "verdict_ok.py",
    _HANDLERS / "verdict_rejected_flow.py",
    _HANDLERS / "donor_verdict_ok.py",
    _HANDLERS / "donor_verdict_rejected_flow.py",
    _HANDLERS / "doctor_reschedule_flow.py",
    _HANDLERS / "doctor_1st_entry_picker.py",
    _HANDLERS / "doctor_2nd_entry_picker.py",
)


@pytest.mark.parametrize("path", _DELETED, ids=lambda p: p.name)
def test_the_doctor_screen_files_are_gone(path: Path) -> None:
    """Pure deletion — no new tools, no new brain rules (design §4.15)."""
    assert not path.exists(), f"{path.name} survived the deletion"


def test_both_doctor_buttons_enter_the_brain_dialog() -> None:
    """EMPTY, CLOSED_* and ACTIVE all enter the SAME buttonless dialog the 🧪
    stage enters — the 1c §4.4 precedent. RED before this task: the handlers
    branched into a picker or a sub-card render."""
    src = (_HANDLERS / "submenu_handler.py").read_text(encoding="utf-8")
    for handler in ("on_doctor_1st_stage", "on_doctor_2nd_stage"):
        body = src.split(f"async def {handler}(", 1)[1].split("\n    # ──", 1)[0]
        assert "enter_producer_dialog" in body, handler
        assert "picker" not in body, handler
        assert "sub_card" not in body, handler


def test_the_treatment_door_survives() -> None:
    """The two-doors rule (§4.15): `verdict_treatment_flow` keeps its
    programmatic entry for the 🤒 track button — deleting the module would
    break 🤒 Лечение, which is conveyor-3 territory and stays untouched."""
    flow = (_HANDLERS / "verdict_treatment_flow.py").read_text(encoding="utf-8")
    assert "def enter_conveyor_treatment" in flow
    assert "entry_filter=None" in flow  # the doctor-screen door is gone
    submenu = (_HANDLERS / "submenu_handler.py").read_text(encoding="utf-8")
    assert "enter_conveyor_treatment" in submenu


def test_the_treatment_sub_card_is_untouched() -> None:
    """Owner ruling 3: «лечение не трогаем пока вообще, это конвейер 3»."""
    for name in (
        "sub_treatment.py",
    ):
        assert (_RENDER / name).exists(), name
    for name in (
        "treatment_done_picker.py",
        "treatment_prolong_flow.py",
        "treatment_cancel_flow.py",
    ):
        assert (_HANDLERS / name).exists(), name


def test_doctor_plan_treatment_step_stays_unlaunched() -> None:
    """KNOWN GAP, by design — do NOT patch this with a stub.

    The 🤒 button on the doctor screen was the only writer of
    `ACTION_SCHEDULED(kind="treatment")` against a doctor's plan step, i.e. the
    only way to mark a prescribed treatment step `started`. With the screen gone
    and conveyor 3 not built, that step stays un-launched. This is the sanctioned
    pattern (`feedback_conveyor_no_interim_stubs`, owner 2026-07-14: big-bang,
    nothing on prod until ready, «дыру поздней фазы не пластырить»), recorded in
    design §4.15 under KNOWN GAP. Conveyor 3 makes treatment its own action and
    owns the launch — a later session must not "fix" this with an interim stub.
    """
    src = (_HANDLERS / "submenu_handler.py").read_text(encoding="utf-8")
    doctor_1st = src.split("async def on_doctor_1st_stage(", 1)[1].split(
        "\n    # ──", 1
    )[0]
    assert "treatment" not in doctor_1st.lower()
