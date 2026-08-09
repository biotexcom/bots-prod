"""Panel items — id/display/kind, ultrasound sub-slots, plain-line render."""

from apps.lab.features.board.panels import (
    AFC_SLOT_ID,
    ANKETA_SLOT_ID,
    panel_block,
    panel_items,
)
from apps.lab.models.enums import LabProgram


def _ids(program: LabProgram) -> set[str]:
    return {i.id for i in panel_items(program)}


def test_surrogate_has_ten_ultrasound_slots_five_zones_plus_video_twins() -> None:
    # F2-56 evolved (owner 2026-08-09): the single «Видео УЗИ» slot became a
    # video twin per ultrasound zone.
    items = panel_items(LabProgram.SURROGATE)
    us = [i for i in items if i.kind == "ultrasound"]
    assert {i.id for i in us} == {
        "us_pelvis",
        "us_abdomen",
        "us_kidneys_bladder",
        "us_thyroid",
        "us_breast",
        "us_video_pelvis",
        "us_video_abdomen",
        "us_video_kidneys_bladder",
        "us_video_thyroid",
        "us_video_breast",
    }


def test_donor_has_two_zones_plus_their_video_twins() -> None:
    us = [i for i in panel_items(LabProgram.DONOR) if i.kind == "ultrasound"]
    assert {i.id for i in us} == {
        "us_pelvis_afc",
        "us_breast",
        "us_video_pelvis",
        "us_video_breast",
    }


def test_surrogate_donor_pelvic_is_afc_variant() -> None:
    ids = _ids(LabProgram.SURROGATE_DONOR)
    assert AFC_SLOT_ID in ids
    assert "us_pelvis" not in ids


def test_all_programs_carry_anketa() -> None:
    for program in LabProgram:
        items = panel_items(program)
        assert ANKETA_SLOT_ID in {i.id for i in items}
        anketa = next(i for i in items if i.id == ANKETA_SLOT_ID)
        assert anketa.is_document is True
        assert anketa.kind == "analysis"


def test_fluorography_gone() -> None:
    for program in LabProgram:
        assert "fluorography" not in _ids(program)


def test_every_item_has_label_ru() -> None:
    for program in LabProgram:
        for item in panel_items(program):
            assert isinstance(item.label_ru, str) and item.label_ru


def test_item_ids_unique_per_program() -> None:
    for program in LabProgram:
        ids = [i.id for i in panel_items(program)]
        assert len(ids) == len(set(ids))


def test_panel_block_renders_display_lines() -> None:
    block = panel_block(LabProgram.DONOR)
    assert block.startswith("⬜ ")
    assert "AMH" in block
