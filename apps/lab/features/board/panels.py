"""Per-program required-analyses panels — the board's `📋 Список` checklist.

Transcribed from `docs/system/apps/potential/normalizer/program-panels.md` at
individual-analysis granularity. LAB1 rendered the ultrasound battery as one line;
LAB2 splits it into SPECIFIC ultrasound sub-slots (design §0b/§2.2) so each УЗИ
type is its own slot the operator fills + completeness counts. Each `PanelItem`
carries a stable snake_case `id` (the slot key — drives snapshot + completeness),
a `display` in UZBEK LATIN (the lab group is hard-UZ; owner decision 2026-07-06,
live acceptance — replaced the earlier language-neutral English labels), and a
`kind` (analysis vs ultrasound). LAB1 renders PLAIN (no marks).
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
    _a("cbc_esr", "Umumiy qon tahlili + EChT"),
    _a("urinalysis", "Umumiy siydik tahlili"),
    _a("pap_smear", "Bachadon bo'yni sitologiyasi (PAP surtma)"),
    _a("toxoplasma", "Toksoplazma IgG/IgM"),
    _a("rubella", "Qizilcha (rubella) IgG"),
    _a("cmv", "Sitomegalovirus IgG/IgM"),
    _a("tsh", "TTG (tireotrop gormon)"),
    _a("free_t4", "Erkin T4"),
    _a("free_t3", "Erkin T3"),
    _a("anti_tpo", "Anti-TPO"),
    _a("prolactin", "Prolaktin"),
    _a("coagulogram", "Koagulogramma"),
    _a("blood_group_rh", "Qon guruhi + Rezus-omil"),
    _a("fasting_glucose", "Och qoringa glyukoza"),
    _a("hba1c", "HbA1c (glikirlangan gemoglobin)"),
    _a("homa_ir", "HOMA-IR"),
    _a("total_bilirubin", "Umumiy bilirubin"),
    _a("alt", "ALT"),
    _a("ast", "AST"),
    _a("hiv", "OIV (HIV)"),
    _a("hep_b", "Gepatit B"),
    _a("hep_c", "Gepatit C"),
    _a("syphilis", "Zaxm (sifilis)"),
    _a("pcr_gonococcus", "PZR: gonokokk"),
    _a("pcr_ureaplasma", "PZR: ureaplazma"),
    _a("pcr_trichomonas", "PZR: trixomonada"),
    _a("pcr_mycoplasma", "PZR: mikoplazma"),
    _a("pcr_chlamydia", "PZR: xlamidiya"),
    _us("us_pelvis", "Kichik tos UZI"),
    _us("us_abdomen", "Qorin bo'shlig'i UZI"),
    _us("us_kidneys_bladder", "Buyraklar va siydik pufagi UZI"),
    _us("us_thyroid", "Qalqonsimon bez UZI"),
    _us("us_breast", "Ko'krak bezlari UZI"),
)

_DONOR: tuple[PanelItem, ...] = (
    _a("amh", "AMG (AMH)"),
    _us("us_pelvis_afc", "Kichik tos UZI + antral follikulalar soni"),
    _a("cbc", "Umumiy qon tahlili"),
    _a("blood_group_rh", "Qon guruhi + Rezus-omil"),
    _a("hiv", "OIV (HIV)"),
    _a("hep_b", "Gepatit B"),
    _a("hep_c", "Gepatit C"),
    _a("syphilis", "Zaxm (sifilis)"),
    _a("infection_smears", "Infeksiyalarga surtmalar"),
    _us("us_breast", "Ko'krak bezlari UZI"),
    _a("fluorography", "Flyuorografiya (tashqarida qilinadi)"),
)

# Union: surrogate + the donor-only delta (panels.md "TRANSITION DELTAS"). The
# shared items (CBC, blood group, HIV/hep/syphilis, ultrasounds) already sit in
# the surrogate set; only AMH, the donor infection smears (≠ the STI PCR panel),
# and the external fluorography are net-new.
_SURROGATE_DONOR: tuple[PanelItem, ...] = (
    *_SURROGATE,
    _a("amh", "AMG (AMH)"),
    _a("infection_smears", "Infeksiyalarga surtmalar"),
    _a("fluorography", "Flyuorografiya (tashqarida qilinadi)"),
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
