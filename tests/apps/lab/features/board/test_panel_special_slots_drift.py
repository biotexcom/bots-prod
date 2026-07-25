"""Drift-lock (design §5.1): the special slot-ids must stay on exactly the
programs the enrichment logic keys on. A future panel edit that drops (or
misplaces) the AFC / анкета / blood slot silently disables the donor-follicle
seatbelt, the multi-page анкета accept, or the blood-group hook — this test
turns that into a red.
"""

from apps.lab.features.board.panels import (
    AFC_SLOT_ID,
    ANKETA_SLOT_ID,
    BLOOD_SLOT_ID,
    UZI_VIDEO_SLOT_ID,
    panel_items,
)
from apps.lab.models.enums import LabProgram


def _carriers(slot_id: str) -> set[LabProgram]:
    return {p for p in LabProgram if slot_id in {i.id for i in panel_items(p)}}


def test_afc_slot_only_on_donor_programs() -> None:
    assert _carriers(AFC_SLOT_ID) == {
        LabProgram.DONOR,
        LabProgram.SURROGATE_DONOR,
    }


def test_anketa_slot_on_every_program() -> None:
    assert _carriers(ANKETA_SLOT_ID) == set(LabProgram)


def test_blood_slot_on_every_program() -> None:
    assert _carriers(BLOOD_SLOT_ID) == {
        LabProgram.SURROGATE,
        LabProgram.SURROGATE_DONOR,
        LabProgram.DONOR,
    }


def test_uzi_video_slot_on_every_program() -> None:
    assert _carriers(UZI_VIDEO_SLOT_ID) == set(LabProgram)
