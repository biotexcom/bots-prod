"""Panel items — id/display/kind, ultrasound sub-slots, plain-line render."""

from apps.lab.features.board.panels import panel_block, panel_items
from apps.lab.models.enums import LabProgram


def test_surrogate_has_five_distinct_ultrasound_slots() -> None:
    items = panel_items(LabProgram.SURROGATE)
    us = [i for i in items if i.kind == "ultrasound"]
    assert len(us) == 5
    assert {i.id for i in us} == {
        "us_pelvis",
        "us_abdomen",
        "us_kidneys_bladder",
        "us_thyroid",
        "us_breast",
    }


def test_donor_has_two_ultrasound_slots() -> None:
    us = [i for i in panel_items(LabProgram.DONOR) if i.kind == "ultrasound"]
    assert {i.id for i in us} == {"us_pelvis_afc", "us_breast"}


def test_item_ids_unique_per_program() -> None:
    for program in LabProgram:
        ids = [i.id for i in panel_items(program)]
        assert len(ids) == len(set(ids))


def test_panel_block_renders_display_lines() -> None:
    block = panel_block(LabProgram.DONOR)
    assert block.startswith("⬜ ")
    assert "AMH" in block
