"""Per-program required-analyses panels — the board's `📋 Список` checklist.

Transcribed from `docs/system/apps/potential/normalizer/program-panels.md` at
individual-analysis granularity. LAB1 rendered the ultrasound battery as one line;
LAB2 splits it into SPECIFIC ultrasound sub-slots (design §0b/§2.2) so each УЗИ
type is its own slot the operator fills + completeness counts. Each `PanelItem`
carries a stable snake_case `id` (the slot key — drives snapshot + completeness),
a language-neutral medical `display` (Latin/English, like the `ИМТ` code-literal),
and a `kind` (analysis vs ultrasound). LAB1 renders PLAIN (no marks).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from apps.lab.models.enums import LabProgram


@dataclass(frozen=True, slots=True)
class PanelItem:
    id: str  # stable slot key (snapshot + completeness)
    display: str  # rendered label (language-neutral medical term)
    kind: Literal["analysis", "ultrasound"]


def _a(slot_id: str, display: str) -> PanelItem:
    return PanelItem(id=slot_id, display=display, kind="analysis")


def _us(slot_id: str, display: str) -> PanelItem:
    return PanelItem(id=slot_id, display=display, kind="ultrasound")


_SURROGATE: tuple[PanelItem, ...] = (
    _a("cbc_esr", "Complete blood count with ESR"),
    _a("urinalysis", "Urinalysis"),
    _a("pap_smear", "Cervical cytology (PAP smear)"),
    _a("toxoplasma", "Toxoplasma IgG/IgM"),
    _a("rubella", "Rubella IgG"),
    _a("cmv", "Cytomegalovirus IgG/IgM"),
    _a("tsh", "TSH"),
    _a("free_t4", "Free T4"),
    _a("free_t3", "Free T3"),
    _a("anti_tpo", "Anti-TPO"),
    _a("prolactin", "Prolactin"),
    _a("coagulogram", "Coagulogram"),
    _a("blood_group_rh", "Blood group + Rh factor"),
    _a("fasting_glucose", "Fasting glucose"),
    _a("hba1c", "HbA1c"),
    _a("homa_ir", "HOMA-IR"),
    _a("total_bilirubin", "Total bilirubin"),
    _a("alt", "ALT"),
    _a("ast", "AST"),
    _a("hiv", "HIV"),
    _a("hep_b", "Hepatitis B"),
    _a("hep_c", "Hepatitis C"),
    _a("syphilis", "Syphilis"),
    _a("pcr_gonococcus", "PCR: gonococcus"),
    _a("pcr_ureaplasma", "PCR: ureaplasma"),
    _a("pcr_trichomonas", "PCR: trichomonas"),
    _a("pcr_mycoplasma", "PCR: mycoplasma"),
    _a("pcr_chlamydia", "PCR: chlamydia"),
    _us("us_pelvis", "Pelvic ultrasound"),
    _us("us_abdomen", "Abdominal ultrasound"),
    _us("us_kidneys_bladder", "Kidneys + bladder ultrasound"),
    _us("us_thyroid", "Thyroid ultrasound"),
    _us("us_breast", "Breast ultrasound"),
)

_DONOR: tuple[PanelItem, ...] = (
    _a("amh", "AMH"),
    _us("us_pelvis_afc", "Pelvic ultrasound with antral follicle count"),
    _a("cbc", "Complete blood count"),
    _a("blood_group_rh", "Blood group + Rh factor"),
    _a("hiv", "HIV"),
    _a("hep_b", "Hepatitis B"),
    _a("hep_c", "Hepatitis C"),
    _a("syphilis", "Syphilis"),
    _a("infection_smears", "Infection smears"),
    _us("us_breast", "Breast ultrasound"),
    _a("fluorography", "Fluorography (external)"),
)

# Union: surrogate + the donor-only delta (panels.md "TRANSITION DELTAS"). The
# shared items (CBC, blood group, HIV/hep/syphilis, ultrasounds) already sit in
# the surrogate set; only AMH, the donor infection smears (≠ the STI PCR panel),
# and the external fluorography are net-new.
_SURROGATE_DONOR: tuple[PanelItem, ...] = (
    *_SURROGATE,
    _a("amh", "AMH"),
    _a("infection_smears", "Infection smears"),
    _a("fluorography", "Fluorography (external)"),
)

PANEL_ITEMS: dict[LabProgram, tuple[PanelItem, ...]] = {
    LabProgram.SURROGATE: _SURROGATE,
    LabProgram.SURROGATE_DONOR: _SURROGATE_DONOR,
    LabProgram.DONOR: _DONOR,
}


def panel_items(program: LabProgram) -> tuple[PanelItem, ...]:
    """The ordered panel items for a program (the slot keys + display labels)."""
    return PANEL_ITEMS[program]


def panel_block(program: LabProgram) -> str:
    """Render the program's checklist as plain ⬜ lines (no marks in LAB1)."""
    return "\n".join(f"⬜ {item.display}" for item in panel_items(program))
