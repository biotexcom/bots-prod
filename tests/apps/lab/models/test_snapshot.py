from apps.lab.features.board.panels import panel_items
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import (
    LabSnapshot,
    Parameter,
    Slot,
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


def test_slot_uzi_fields_default_and_roundtrip() -> None:
    slot = Slot(panel_item="x")
    assert slot.conclusion is None
    assert slot.recommendation is None
    assert slot.has_finding is False

    # Simulate an OLD jsonb snapshot that predates the УЗИ fields: dump, strip the
    # three keys from every slot, and re-validate — Pydantic defaults must absorb
    # the absence (database.md §20, no migration).
    snap = build_initial_snapshot(LabProgram.SURROGATE, passport_name=None)
    raw = snap.model_dump(mode="json")
    for slot_dict in raw["slots"]:
        for key in ("conclusion", "recommendation", "has_finding"):
            slot_dict.pop(key, None)
    parsed = LabSnapshot.model_validate(raw)
    assert all(
        s.conclusion is None and s.recommendation is None and s.has_finding is False
        for s in parsed.slots
    )
