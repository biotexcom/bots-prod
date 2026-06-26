"""Per-program required-analyses panels — the board's `📋 Список` checklist.

Transcribed from `docs/potential/system/normalizer/program-panels.md` at
individual-analysis granularity (the ultrasound battery stays one line so the
caption fits the 1024-char limit). LAB1 renders them PLAIN (no marks); the
🟢-collected logic is LAB2. The clinic panel evolves — confirm the canonical
list with the clinic before relying on it (per the source note). Item strings
are language-neutral medical terms (Latin/English), like the `ИМТ` code-literal.
"""

from __future__ import annotations

from lab.models.enums import LabProgram

_SURROGATE: tuple[str, ...] = (
    "Complete blood count with ESR",
    "Urinalysis",
    "Cervical cytology (PAP smear)",
    "Toxoplasma IgG/IgM",
    "Rubella IgG",
    "Cytomegalovirus IgG/IgM",
    "TSH",
    "Free T4",
    "Free T3",
    "Anti-TPO",
    "Prolactin",
    "Coagulogram",
    "Blood group + Rh factor",
    "Fasting glucose",
    "HbA1c",
    "HOMA-IR",
    "Total bilirubin",
    "ALT",
    "AST",
    "HIV",
    "Hepatitis B",
    "Hepatitis C",
    "Syphilis",
    "PCR: gonococcus",
    "PCR: ureaplasma",
    "PCR: trichomonas",
    "PCR: mycoplasma",
    "PCR: chlamydia",
    "Ultrasound: pelvis, abdomen, kidneys + bladder, thyroid, breast",
)

_DONOR: tuple[str, ...] = (
    "AMH",
    "Pelvic ultrasound with antral follicle count",
    "Complete blood count",
    "Blood group + Rh factor",
    "HIV",
    "Hepatitis B",
    "Hepatitis C",
    "Syphilis",
    "Infection smears",
    "Breast ultrasound",
    "Fluorography (external)",
)

# Union: surrogate + the donor-only delta (panels.md "TRANSITION DELTAS"). The
# shared items (CBC, blood group, HIV/hep/syphilis, ultrasounds) already sit in
# the surrogate set; only AMH, the donor infection smears (≠ the STI PCR panel),
# and the external fluorography are net-new.
_SURROGATE_DONOR: tuple[str, ...] = (
    *_SURROGATE,
    "AMH",
    "Infection smears",
    "Fluorography (external)",
)

PANELS: dict[LabProgram, tuple[str, ...]] = {
    LabProgram.SURROGATE: _SURROGATE,
    LabProgram.SURROGATE_DONOR: _SURROGATE_DONOR,
    LabProgram.DONOR: _DONOR,
}


def panel_block(program: LabProgram) -> str:
    """Render the program's checklist as plain ⬜ lines (no marks in LAB1)."""
    items = PANELS[program]
    return "\n".join(f"⬜ {item}" for item in items)
