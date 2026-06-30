from apps.lab.features.board.panels import panel_items
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import (
    LabSnapshot,
    Parameter,
    build_initial_snapshot,
    deviations,
)


def test_initial_snapshot_one_empty_slot_per_panel_item() -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, passport_name="Rahmonova M.")
    assert len(snap.slots) == len(panel_items(LabProgram.DONOR))
    assert all(not s.filled for s in snap.slots)
    assert snap.passport_name == "Rahmonova M."
    assert snap.collected is False


def test_deviations_is_derived_view_over_filled_slots() -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, passport_name=None)
    slots = list(snap.slots)
    slots[0] = slots[0].model_copy(
        update={
            "filled": True,
            "parameters": [
                Parameter(
                    name="Hb", value="180", unit="g/L", reference="≤150", flag="above"
                ),
                Parameter(
                    name="WBC", value="6", unit="", reference="4-9", flag="normal"
                ),
            ],
        }
    )
    snap = snap.model_copy(update={"slots": slots})
    devs = deviations(snap)
    assert len(devs) == 1
    assert devs[0][1].name == "Hb"


def test_snapshot_roundtrips_through_jsonb_dict() -> None:
    snap = build_initial_snapshot(LabProgram.SURROGATE, passport_name=None)
    again = LabSnapshot.model_validate(snap.model_dump(mode="json"))
    assert again == snap
