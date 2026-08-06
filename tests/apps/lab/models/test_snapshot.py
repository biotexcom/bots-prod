from apps.lab.features.board.panels import panel_items
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import (
    LabSnapshot,
    Parameter,
    Slot,
    build_initial_snapshot,
    deviations,
    finding_entries,
)


def test_initial_snapshot_one_empty_slot_per_panel_item() -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, passport_name="Rahmonova M.")
    assert len(snap.slots) == len(panel_items(LabProgram.DONOR))
    assert all(not s.filled for s in snap.slots)
    assert snap.passport_name == "Rahmonova M."
    assert snap.collected is False


def test_mixup_cleared_names_defaults_to_empty_on_a_legacy_snapshot() -> None:
    """database.md §20: the field is ADDITIVE, so a snapshot written before this
    phase — every row in the dev DB — must still parse."""
    legacy = {
        "program": LabProgram.DONOR.value,
        "passport_name": "Rahmonova M.",
        "slots": [],
    }
    assert LabSnapshot.model_validate(legacy).mixup_cleared_names == ()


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


def _donor_snapshot_with(*slots: Slot) -> LabSnapshot:
    base = build_initial_snapshot(LabProgram.DONOR, passport_name=None)
    by_item = {s.panel_item: s for s in slots}
    merged = [by_item.get(s.panel_item, s) for s in base.slots]
    return base.model_copy(update={"slots": merged})


def test_finding_entries_emits_only_flagged_filled_slots() -> None:
    snap = _donor_snapshot_with(
        Slot(
            panel_item="us_pelvis_afc",
            filled=True,
            has_finding=True,
            conclusion="аденомиоз матки",
        ),
        Slot(panel_item="us_breast", filled=True, has_finding=False),
        Slot(panel_item="amh", filled=False),
    )
    entries = finding_entries(snap)
    assert entries == [
        {
            "kind": "finding",
            "panel_item": "us_pelvis_afc",
            "label": "УЗИ малого таза + подсчёт антральных фолликулов",
            "finding_text": "аденомиоз матки",
        }
    ]


def test_finding_entries_empty_when_no_findings() -> None:
    snap = _donor_snapshot_with(
        Slot(panel_item="us_pelvis_afc", filled=True, has_finding=False),
    )
    assert finding_entries(snap) == []


def test_finding_entries_ignores_non_ultrasound_slot() -> None:
    # ф4 carry-forward pin 4: a finding must be a УЗИ finding — an analysis slot
    # flagged has_finding (e.g. blood group) is NOT a УЗИ conclusion.
    snap = _donor_snapshot_with(
        Slot(
            panel_item="blood_group_rh",
            filled=True,
            has_finding=True,
            conclusion="not an ultrasound finding",
        ),
    )
    assert finding_entries(snap) == []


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


def test_board_expanded_defaults_false() -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, "X")
    assert snap.board_expanded is False


def test_board_expanded_backcompat_missing_key_defaults_false() -> None:
    # database.md §20: old JSONB rows predate the F2-54 key — they must parse
    # with the collapsed default (the Slot УЗИ-fields roundtrip precedent).
    snap = build_initial_snapshot(LabProgram.SURROGATE, None)
    dumped = snap.model_dump()
    dumped.pop("board_expanded")
    assert LabSnapshot.model_validate(dumped).board_expanded is False
