"""Re-cutting a send's panel when her program changes (fix-3 §4.14).

The switch is only legal BEFORE she comes to the lab, so in practice the slots
are empty — but the merge is written to survive the defensive path anyway: what
the operator already filled and the new panel still asks for must never be lost.
"""

from __future__ import annotations

from apps.lab.features.board.panels import panel_items
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import (
    Slot,
    build_initial_snapshot,
    carried_forward_snapshot,
    merge_snapshot_for_program,
)


def _filled(snapshot_slot_id: str) -> Slot:
    return Slot(
        panel_item=snapshot_slot_id,
        filled=True,
        file_id="f-1",
        analysis_name="Qon guruhi",
    )


def test_a_shared_slot_keeps_everything_it_already_holds() -> None:
    before = build_initial_snapshot(LabProgram.DONOR, "SARTBAEVA MOHIRA")
    before = before.model_copy(
        update={
            "slots": [
                _filled("blood_group_rh") if s.panel_item == "blood_group_rh" else s
                for s in before.slots
            ]
        }
    )

    after = merge_snapshot_for_program(before, LabProgram.SURROGATE)

    kept = next(s for s in after.slots if s.panel_item == "blood_group_rh")
    assert kept.filled is True
    assert kept.file_id == "f-1"


def test_a_slot_the_new_panel_does_not_ask_for_drops() -> None:
    before = build_initial_snapshot(LabProgram.DONOR, None)
    assert any(s.panel_item == "amh" for s in before.slots)

    after = merge_snapshot_for_program(before, LabProgram.SURROGATE)

    assert not any(s.panel_item == "amh" for s in after.slots)


def test_the_new_panel_is_complete_and_in_its_own_order() -> None:
    before = build_initial_snapshot(LabProgram.DONOR, None)

    after = merge_snapshot_for_program(before, LabProgram.SURROGATE)

    assert [s.panel_item for s in after.slots] == [
        item.id for item in panel_items(LabProgram.SURROGATE)
    ]


def test_the_program_and_her_name_travel_with_the_snapshot() -> None:
    before = build_initial_snapshot(LabProgram.DONOR, "SARTBAEVA MOHIRA")

    after = merge_snapshot_for_program(before, LabProgram.SURROGATE)

    assert after.program is LabProgram.SURROGATE
    assert after.passport_name == "SARTBAEVA MOHIRA"


def test_a_switch_to_the_same_program_changes_nothing() -> None:
    before = build_initial_snapshot(LabProgram.DONOR, None)

    assert merge_snapshot_for_program(before, LabProgram.DONOR) == before


def test_carried_forward_snapshot_resets_the_mixup_mark() -> None:
    """`mixup_cleared_names` is ROUND-scoped bookkeeping: it records which
    ARRIVED siblings a worker's answer covered on THIS visit. Carrying it into a
    new round would silently disarm the belt against a twin the new round's
    worker was never asked about — so it joins the reset list beside
    trail/collected, exactly as that list's own standing comment instructs."""
    previous = build_initial_snapshot(LabProgram.DONOR, "SARTBAEVA MOHIRA").model_copy(
        update={"mixup_cleared_names": ("Enderbayeva Muslima",)}
    )

    after = carried_forward_snapshot(previous, LabProgram.DONOR, "SARTBAEVA MOHIRA")

    assert after.mixup_cleared_names == ()
