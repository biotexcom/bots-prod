"""Per-program required-analyses panels — the checklist inside the board card.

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

# Special slot ids the ф3 enrichment logic keys on (design §5.1 — centralized so
# the ids never string-drift). AFC_SLOT_ID (seatbelt) + BLOOD_SLOT_ID (blood hook)
# are read by prod code; ANKETA_SLOT_ID is pinned only by the special-slot drift-lock
# test — the анкета multi-page dedup keys on the generic PanelItem.is_document flag,
# not on this id.
AFC_SLOT_ID = "us_pelvis_afc"  # donor pelvic УЗИ with antral-follicle count
ANKETA_SLOT_ID = "anketa"  # регистратура paper questionnaire (multi-page document)
BLOOD_SLOT_ID = "blood_group_rh"  # group + Rh — feeds contacts.blood_type

# F2-56 evolved (owner 2026-08-09, live acceptance): the single «Видео УЗИ»
# slot became a video TWIN per ultrasound zone in the program's own panel —
# five separate clips fill one each, one combined sweep fills every zone it
# names. Keys = the zone CONCLUSION slot (the donor AFC pelvic variant maps to
# the same pelvic video), values = its video slot. The matcher resolves a
# clip's organ words to the CONCLUSION slot (that is where the organ stems
# live), then follows this map to the video twin.
VIDEO_TWIN_BY_US_SLOT: dict[str, str] = {
    "us_pelvis": "us_video_pelvis",
    AFC_SLOT_ID: "us_video_pelvis",
    "us_abdomen": "us_video_abdomen",
    "us_kidneys_bladder": "us_video_kidneys_bladder",
    "us_thyroid": "us_video_thyroid",
    "us_breast": "us_video_breast",
}
UZI_VIDEO_SLOT_IDS: frozenset[str] = frozenset(VIDEO_TWIN_BY_US_SLOT.values())


@dataclass(frozen=True, slots=True)
class PanelItem:
    id: str  # stable slot key (snapshot + completeness)
    display: str  # rendered label (UZBEK LATIN — the lab group is hard-UZ)
    kind: Literal["analysis", "ultrasound"]
    label_ru: (
        str  # RU medical term — rides the sink payload (potential never imports panels)
    )
    is_document: bool = (
        False  # a paper document (анкета): multi-page, no freshness dedup
    )
    # lab-one §4.12: the printed spellings `slot_matcher` matches an analysis
    # name against. Filled from `_ALIASES` by the constructors below, never by
    # hand at a call site — one table, so a new spelling has one home.
    aliases: tuple[str, ...] = ()


# lab-one §4.12 — the printed-spelling dictionary the CODE matcher routes on.
#
# Matching is exact-or-substring against the NORMALIZED (casefolded, Cyrillic
# transliterated, punctuation stripped) alias, so every entry must be a
# DISTINCTIVE fragment: «B» would claim every form on the table. Each slot's
# own `display` (UZ) and `label_ru` are added automatically — this table is the
# extra spellings real forms print, including the abbreviations Uzbek labs use.
#
# A missing alias costs an escalation (visible, one brain sentence). A
# too-greedy alias costs a WRONG slot fill (invisible) — so when in doubt, the
# longer fragment wins.
_ALIASES: dict[str, tuple[str, ...]] = {
    "cbc_esr": ("ОАК", "общий анализ крови", "клинический анализ крови", "СОЭ"),
    "cbc": ("ОАК", "общий анализ крови", "клинический анализ крови"),
    "urinalysis": ("ОАМ", "общий анализ мочи", "анализ мочи", "siydik tahlili"),
    "pap_smear": (
        "ПАП",
        "PAP",
        "цитология",
        "онкоцитология",
        "цитологическое исследование",
    ),
    "toxoplasma": ("токсоплазм", "toxoplasma", "toksoplazma"),
    "rubella": ("краснух", "rubella", "qizilcha"),
    "cmv": ("цитомегаловирус", "ЦМВ", "CMV", "sitomegalovirus"),
    "tsh": ("ТТГ", "TSH", "тиреотропный", "tireotrop"),
    "free_t4": ("Т4 свободный", "свободный Т4", "FT4", "erkin T4"),
    "free_t3": ("Т3 свободный", "свободный Т3", "FT3", "erkin T3"),
    "anti_tpo": ("анти-ТПО", "АТ-ТПО", "anti-TPO", "антитела к ТПО"),
    "prolactin": ("пролактин", "prolactin", "prolaktin"),
    "coagulogram": ("коагулограмм", "гемостазиограмм", "koagulogramma"),
    "blood_group_rh": ("группа крови", "резус", "qon guruhi", "rezus"),
    "fasting_glucose": ("глюкоза", "сахар крови", "glyukoza", "glucose"),
    "hba1c": ("HbA1c", "гликированный гемоглобин", "гликозилированный гемоглобин"),
    # NO bare «homa» stem: it substring-matches inside «trachomatis» and ate a
    # chlamydia row live (2026-08-09). Real blanks print «HOMA-IR» or «Индекс
    # инсулинорезистентности (HOMA-IR)» — both still match below.
    "homa_ir": ("HOMA-IR", "индекс HOMA", "инсулинорезистентност"),
    "total_bilirubin": ("билирубин", "bilirubin"),
    "alt": ("АЛТ", "аланинаминотрансфераза"),
    "ast": ("АСТ", "аспартатаминотрансфераза"),
    "hiv": ("ВИЧ", "HIV", "OIV", "форма 50"),
    "hep_b": ("гепатит B", "гепатит В", "HBsAg", "HBs Ag", "gepatit B"),
    "hep_c": ("гепатит C", "гепатит С", "anti-HCV", "HCV", "gepatit C"),
    # «RW» is how Uzbek labs print it, but a two-character alias matched as a
    # SUBSTRING claims almost any form — the wrong-slot failure mode. The
    # spelled-out form covers the same documents safely.
    "syphilis": ("сифилис", "вассерман", "РМП", "TPHA", "zaxm", "sifilis"),
    "pcr_gonococcus": ("гонокок", "Neisseria gonorrhoeae", "gonokokk"),
    "pcr_ureaplasma": ("уреаплазм", "Ureaplasma", "ureaplazma"),
    "pcr_trichomonas": ("трихомонад", "Trichomonas", "trixomonada"),
    "pcr_mycoplasma": ("микоплазм", "Mycoplasma", "mikoplazma"),
    "pcr_chlamydia": ("хламид", "Chlamydia", "xlamidiya"),
    # Ultrasound stems carry the ORGAN vocabulary too (owner 2026-08-09, live
    # acceptance): a conclusion titled by organ — «УЗИ матки», «Bachadon UTT» —
    # must land in its slot without chasing each lab's wording. Organs are a
    # short CLOSED medical set, so a dictionary IS the universal fix here
    # (unlike analysis names, which get the row-level arm instead).
    "us_pelvis": (
        "УЗИ малого таза",
        "УЗИ ОМТ",
        "органов малого таза",
        "малый таз",
        "pelvis",
        "kichik tos",
        "матк",  # матка / матки
        "яичник",
        "придатк",
        "эндометри",
        "uterus",
        "ovar",  # ovary / ovaries / ovarian
        "bachadon",
        "tuxumdon",
    ),
    "us_abdomen": (
        "УЗИ брюшной",
        "органов брюшной полости",
        "брюшн",
        "abdom",
        "УЗИ ОБП",
        "qorin",
        "печен",  # печень / печени
        "желчн",
        "поджелудочн",
        "селезёнк",
        "селезенк",
        "liver",
        "gallbladder",
        "pancreas",
        "spleen",
        "jigar",
        "o't pufagi",
    ),
    "us_kidneys_bladder": (
        "УЗИ почек",
        "мочевого пузыря",
        "почк",
        "kidney",
        "buyraklar",
        "мочевой пузырь",
        "bladder",
        "buyrak",
        "siydik pufagi",
    ),
    "us_thyroid": (
        "щитовидной железы",
        "щитовидн",
        "thyroid",
        "УЗИ ЩЖ",
        "qalqonsimon",
    ),
    "us_breast": (
        "молочных желёз",
        "молочных желез",
        "молочн",
        "breast",
        "УЗИ МЖ",
        "ko'krak bezlari",
        "mammar",  # mammary glands («грудн» deliberately absent: it would
        # false-match «грудная клетка» — a chest X-ray is not a breast US)
        "sut bezlari",
    ),
    "amh": ("АМГ", "AMH", "антимюллеров", "anti-Mullerian"),
    "infection_smears": ("мазок на инфекции", "мазки на инфекции", "мазок на флору"),
    # The AFC pelvic variant REPLACES us_pelvis on donor programs (they never
    # coexist in one panel), so it must carry the same pelvic ORGAN stems — a
    # donor's pelvic clip or organ-titled conclusion has no other slot to
    # resolve to.
    AFC_SLOT_ID: (
        "антральных фолликулов",
        "подсчёт фолликулов",
        "antral follikula",
        "УЗИ малого таза",
        "УЗИ ОМТ",
        "органов малого таза",
        "малый таз",
        "pelvis",
        "kichik tos",
        "матк",
        "яичник",
        "придатк",
        "эндометри",
        "uterus",
        "ovar",
        "bachadon",
        "tuxumdon",
    ),
    ANKETA_SLOT_ID: ("анкета", "anketa"),
    # Video slots carry NO organ stems on purpose: organ words must keep
    # resolving to exactly ONE slot (the conclusion slot) from a paper title;
    # the video twin is reached only through VIDEO_TWIN_BY_US_SLOT, and only
    # for an actual video file.
}


def _aliases_for(slot_id: str, display: str, label_ru: str) -> tuple[str, ...]:
    return (display, label_ru, *_ALIASES.get(slot_id, ()))


def _a(slot_id: str, display: str, label_ru: str) -> PanelItem:
    return PanelItem(
        id=slot_id,
        display=display,
        kind="analysis",
        label_ru=label_ru,
        aliases=_aliases_for(slot_id, display, label_ru),
    )


def _us(slot_id: str, display: str, label_ru: str) -> PanelItem:
    return PanelItem(
        id=slot_id,
        display=display,
        kind="ultrasound",
        label_ru=label_ru,
        aliases=_aliases_for(slot_id, display, label_ru),
    )


def _doc(slot_id: str, display: str, label_ru: str) -> PanelItem:
    return PanelItem(
        id=slot_id,
        display=display,
        kind="analysis",
        label_ru=label_ru,
        is_document=True,
        aliases=_aliases_for(slot_id, display, label_ru),
    )


_ANKETA_ITEM = _doc(ANKETA_SLOT_ID, "Anketa", "Анкета")
_AFC_PELVIS_ITEM = _us(
    AFC_SLOT_ID,
    "Kichik tos UZI + antral follikulalar soni",
    "УЗИ малого таза + подсчёт антральных фолликулов",
)
_VIDEO_PELVIS = _us(
    "us_video_pelvis", "Kichik tos UZI videosi", "Видео УЗИ малого таза"
)
_VIDEO_ABDOMEN = _us(
    "us_video_abdomen", "Qorin bo'shlig'i UZI videosi", "Видео УЗИ брюшной полости"
)
_VIDEO_KIDNEYS = _us(
    "us_video_kidneys_bladder",
    "Buyraklar va siydik pufagi UZI videosi",
    "Видео УЗИ почек и мочевого пузыря",
)
_VIDEO_THYROID = _us(
    "us_video_thyroid", "Qalqonsimon bez UZI videosi", "Видео УЗИ щитовидной железы"
)
_VIDEO_BREAST = _us(
    "us_video_breast", "Ko'krak bezlari UZI videosi", "Видео УЗИ молочных желёз"
)

_SURROGATE: tuple[PanelItem, ...] = (
    _a("cbc_esr", "Umumiy qon tahlili + EChT", "Общий анализ крови + СОЭ"),
    _a("urinalysis", "Umumiy siydik tahlili", "Общий анализ мочи"),
    _a(
        "pap_smear",
        "Bachadon bo'yni sitologiyasi (PAP surtma)",
        "Цитология шейки матки (ПАП-мазок)",
    ),
    _a("toxoplasma", "Toksoplazma IgG/IgM", "Токсоплазма IgG/IgM"),
    _a("rubella", "Qizilcha (rubella) IgG", "Краснуха (rubella) IgG"),
    _a("cmv", "Sitomegalovirus IgG/IgM", "Цитомегаловирус IgG/IgM"),
    _a("tsh", "TTG (tireotrop gormon)", "ТТГ (тиреотропный гормон)"),
    _a("free_t4", "Erkin T4", "Свободный Т4"),
    _a("free_t3", "Erkin T3", "Свободный Т3"),
    _a("anti_tpo", "Anti-TPO", "Анти-ТПО"),
    _a("prolactin", "Prolaktin", "Пролактин"),
    _a("coagulogram", "Koagulogramma", "Коагулограмма"),
    _a("blood_group_rh", "Qon guruhi + Rezus-omil", "Группа крови + резус-фактор"),
    _a("fasting_glucose", "Och qoringa glyukoza", "Глюкоза натощак"),
    _a("hba1c", "HbA1c (glikirlangan gemoglobin)", "HbA1c (гликированный гемоглобин)"),
    _a("homa_ir", "HOMA-IR", "HOMA-IR"),
    _a("total_bilirubin", "Umumiy bilirubin", "Общий билирубин"),
    _a("alt", "ALT", "АЛТ"),
    _a("ast", "AST", "АСТ"),
    _a("hiv", "OIV (HIV)", "ВИЧ (HIV)"),
    _a("hep_b", "Gepatit B", "Гепатит B"),
    _a("hep_c", "Gepatit C", "Гепатит C"),
    _a("syphilis", "Zaxm (sifilis)", "Сифилис"),
    _a("pcr_gonococcus", "PZR: gonokokk", "ПЦР: гонококк"),
    _a("pcr_ureaplasma", "PZR: ureaplazma", "ПЦР: уреаплазма"),
    _a("pcr_trichomonas", "PZR: trixomonada", "ПЦР: трихомонада"),
    _a("pcr_mycoplasma", "PZR: mikoplazma", "ПЦР: микоплазма"),
    _a("pcr_chlamydia", "PZR: xlamidiya", "ПЦР: хламидия"),
    _us("us_pelvis", "Kichik tos UZI", "УЗИ малого таза"),
    _us("us_abdomen", "Qorin bo'shlig'i UZI", "УЗИ брюшной полости"),
    _us(
        "us_kidneys_bladder",
        "Buyraklar va siydik pufagi UZI",
        "УЗИ почек и мочевого пузыря",
    ),
    _us("us_thyroid", "Qalqonsimon bez UZI", "УЗИ щитовидной железы"),
    _us("us_breast", "Ko'krak bezlari UZI", "УЗИ молочных желёз"),
    _VIDEO_PELVIS,
    _VIDEO_ABDOMEN,
    _VIDEO_KIDNEYS,
    _VIDEO_THYROID,
    _VIDEO_BREAST,
    _ANKETA_ITEM,
)

_DONOR: tuple[PanelItem, ...] = (
    _a("amh", "AMG (AMH)", "АМГ (AMH)"),
    _AFC_PELVIS_ITEM,
    _a("cbc", "Umumiy qon tahlili", "Общий анализ крови"),
    _a("blood_group_rh", "Qon guruhi + Rezus-omil", "Группа крови + резус-фактор"),
    _a("hiv", "OIV (HIV)", "ВИЧ (HIV)"),
    _a("hep_b", "Gepatit B", "Гепатит B"),
    _a("hep_c", "Gepatit C", "Гепатит C"),
    _a("syphilis", "Zaxm (sifilis)", "Сифилис"),
    _a("infection_smears", "Infeksiyalarga surtmalar", "Мазки на инфекции"),
    _us("us_breast", "Ko'krak bezlari UZI", "УЗИ молочных желёз"),
    _VIDEO_PELVIS,
    _VIDEO_BREAST,
    _ANKETA_ITEM,
)

# Union: surrogate + the donor-only delta (panels.md "TRANSITION DELTAS"). The
# shared items (CBC, blood group, HIV/hep/syphilis, ultrasounds, анкета) already
# sit in the surrogate set; only AMH and the donor infection smears (≠ the STI
# PCR panel) are net-new. The pelvic УЗИ is swapped to the antral-follicle-count
# variant here (she donates eggs); fluorography is dropped (ф3 design §4.6).
_SURROGATE_DONOR: tuple[PanelItem, ...] = (
    *(_AFC_PELVIS_ITEM if i.id == "us_pelvis" else i for i in _SURROGATE),
    _a("amh", "AMG (AMH)", "АМГ (AMH)"),
    _a("infection_smears", "Infeksiyalarga surtmalar", "Мазки на инфекции"),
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
