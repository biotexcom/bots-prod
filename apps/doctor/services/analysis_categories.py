"""Medical categories for the doctor's analyses summary (fix-4 F2-55-доп-2).

The owner's summary groups a girl's analyses under medical headings —
«**Кровь и моча:** ОАК+СОЭ, общий анализ мочи / **Гормоны:** ТТГ, Т4 св., …» —
and no such grouping exists in the data: a `PanelItem` carries only
`id · display · kind · label_ru · is_document`. So the map is authored here,
beside nothing else, and drift-locked by a test that walks every panel item of
every program.

Order is the owner's own order in his worked example — it is the order the
doctor reads, not an alphabetical one.
"""

from __future__ import annotations

from enum import StrEnum

import structlog

logger = structlog.get_logger(__name__)


class AnalysisCategory(StrEnum):
    """A summary heading. English values (the house enum doctrine); the RU/UZ
    titles live in `DoctorBoardTemplates.analysis_category`."""

    BLOOD_URINE = "blood_urine"
    SMEARS = "smears"
    TORCH = "torch"
    HORMONES = "hormones"
    COAGULATION = "coagulation"
    BLOOD_GROUP = "blood_group"
    METABOLISM = "metabolism"
    LIVER = "liver"
    INFECTIONS = "infections"
    PCR = "pcr"
    OTHER = "other"


# The map, slot id → category. Covers every analysis slot id across the three
# programs (the surrogate non-document analysis slots + donor's amh /
# infection_smears / cbc — the drift-lock walks them all, so the count lives
# in the test, not here). A new panel item that lands here unmapped falls into
# OTHER and pages a WARNING — it must never vanish from a doctor's summary.
CATEGORY_BY_SLOT: dict[str, AnalysisCategory] = {
    "cbc_esr": AnalysisCategory.BLOOD_URINE,
    "cbc": AnalysisCategory.BLOOD_URINE,
    "urinalysis": AnalysisCategory.BLOOD_URINE,
    "pap_smear": AnalysisCategory.SMEARS,
    "infection_smears": AnalysisCategory.SMEARS,
    "toxoplasma": AnalysisCategory.TORCH,
    "rubella": AnalysisCategory.TORCH,
    "cmv": AnalysisCategory.TORCH,
    "tsh": AnalysisCategory.HORMONES,
    "free_t4": AnalysisCategory.HORMONES,
    "free_t3": AnalysisCategory.HORMONES,
    "anti_tpo": AnalysisCategory.HORMONES,
    "prolactin": AnalysisCategory.HORMONES,
    "amh": AnalysisCategory.HORMONES,
    "coagulogram": AnalysisCategory.COAGULATION,
    "blood_group_rh": AnalysisCategory.BLOOD_GROUP,
    "fasting_glucose": AnalysisCategory.METABOLISM,
    "hba1c": AnalysisCategory.METABOLISM,
    "homa_ir": AnalysisCategory.METABOLISM,
    "total_bilirubin": AnalysisCategory.LIVER,
    "alt": AnalysisCategory.LIVER,
    "ast": AnalysisCategory.LIVER,
    "hiv": AnalysisCategory.INFECTIONS,
    "hep_b": AnalysisCategory.INFECTIONS,
    "hep_c": AnalysisCategory.INFECTIONS,
    "syphilis": AnalysisCategory.INFECTIONS,
    "pcr_gonococcus": AnalysisCategory.PCR,
    "pcr_ureaplasma": AnalysisCategory.PCR,
    "pcr_trichomonas": AnalysisCategory.PCR,
    "pcr_mycoplasma": AnalysisCategory.PCR,
    "pcr_chlamydia": AnalysisCategory.PCR,
}

# Reading order: the owner's own sequence, with OTHER last so an unmapped slot
# is visible at the bottom rather than hidden mid-list.
CATEGORY_ORDER: tuple[AnalysisCategory, ...] = (
    AnalysisCategory.BLOOD_URINE,
    AnalysisCategory.SMEARS,
    AnalysisCategory.TORCH,
    AnalysisCategory.HORMONES,
    AnalysisCategory.COAGULATION,
    AnalysisCategory.BLOOD_GROUP,
    AnalysisCategory.METABOLISM,
    AnalysisCategory.LIVER,
    AnalysisCategory.INFECTIONS,
    AnalysisCategory.PCR,
    AnalysisCategory.OTHER,
)


def category_of(slot_id: str) -> AnalysisCategory:
    """The heading a slot belongs under. An unknown id lands in OTHER and pages
    a WARNING — a panel item nobody categorized must still reach the doctor."""
    category = CATEGORY_BY_SLOT.get(slot_id)
    if category is None:
        logger.warning("doctor_delivery_uncategorized_slot", slot_id=slot_id)
        return AnalysisCategory.OTHER
    return category
