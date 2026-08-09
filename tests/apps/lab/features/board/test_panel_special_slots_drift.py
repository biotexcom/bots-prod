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
    UZI_VIDEO_SLOT_IDS,
    VIDEO_TWIN_BY_US_SLOT,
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


def test_every_program_carries_a_video_twin_for_each_of_its_us_slots() -> None:
    """F2-56 evolved (owner 2026-08-09): the single «Видео УЗИ» slot became a
    video twin per ultrasound zone — each program carries exactly the twins of
    its own conclusion slots, so a program can never demand a video of a zone
    it does not examine (nor examine a zone without wanting its recording)."""
    for program in LabProgram:
        ids = {i.id for i in panel_items(program)}
        expected_twins = {
            twin for us, twin in VIDEO_TWIN_BY_US_SLOT.items() if us in ids
        }
        assert expected_twins, f"{program.value} has no ultrasound zones at all"
        assert ids & UZI_VIDEO_SLOT_IDS == expected_twins, program.value


def test_every_panel_item_of_every_program_has_aliases() -> None:
    """lab-one §4.12: the CODE matcher routes on `PanelItem.aliases`. A slot
    with none can never be filled — the file would escalate forever, silently
    turning one panel line into permanent brain work."""
    for program in LabProgram:
        for item in panel_items(program):
            assert item.aliases, f"{program.value}/{item.id} has no aliases"
            assert len(item.aliases) >= 2, f"{program.value}/{item.id}: {item.aliases}"


def test_no_alias_is_short_enough_to_claim_every_form() -> None:
    """Matching is exact-or-SUBSTRING, so a two-character alias would fire on
    almost any printed name — the wrong-slot failure mode."""
    for program in LabProgram:
        for item in panel_items(program):
            for alias in item.aliases:
                assert len(alias.strip()) >= 3, f"{item.id}: {alias!r}"
