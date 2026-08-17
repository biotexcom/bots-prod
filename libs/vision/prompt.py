"""The shared vision-extraction preamble (fix-4 §4.5а / §3.5 PLACE rule 1).

One constant, TWO consumers — the Gemini eye (`gemini_reader.py`) and the
Claude eye (`claude_reader.py`). Grill §5.3b: the preamble existed only in
the Gemini eye and its absence made every successful Claude read parse as
`unreadable` — a third eye (or a prompt refactor) must not drop it again,
so both eyes import THIS name.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from google.genai import types

from libs.models.enums import Surface

# Neutral extraction persona (DRAFT — tuned against real LAB samples at
# acceptance, harden-skill brain-template.md). The caller's per-file
# `prompt` is appended.
NEUTRAL_VISION_PROMPT = (
    "You are a document-reading eye. Transcribe EXACTLY what is printed or shown "
    "in the attached medical file — analysis values with their units and the "
    "reference ranges AS PRINTED, form headers, dates, and any written "
    "conclusion. Do NOT diagnose, interpret, judge, or add anything not present "
    "in the file. Reply with a single JSON object: "
    '{"doc_type": '
    '"<analysis_form|conclusion|ultrasound_video|passport|selfie|receipt|'
    'screenshot|document|other|unreadable>", '
    '"fields": {"<label>": "<value as printed>"}}. '
    'If the file is unreadable, reply {"doc_type": "unreadable", "fields": {}}.'
)

# The manager surface's PERCEPTION layer (vision-speed §4.2). The eye
# TRANSCRIBES — it never interprets, never judges a document and never checks a
# strip: the brain interprets, the CODE does the arithmetic. Passport fields are
# a FIXED key set so three consumers (this prompt · the link tool's schema ·
# libs.core.passport_dates) can be drift-locked against one another.
PASSPORT_FIELDS: Final[tuple[str, ...]] = (
    "surname",
    "given_name",
    "patronymic",
    "dob",
    "passport_no",
    "expiry_date",
    "doc_type_detail",
)

PERCEPTION_PROMPT_IMAGE = (
    "You are a reading eye. Transcribe EXACTLY what is on the attached image. "
    "Never interpret, diagnose, judge or add anything that is not printed or "
    "shown. Dates are ISO YYYY-MM-DD; every other value is copied AS PRINTED. "
    "Reply with a single JSON object.\n"
    "If it is a passport or ID card: "
    '{"doc_type": "passport", "fields": {"surname": "", "given_name": "", '
    '"patronymic": "", "dob": "", "passport_no": "", "expiry_date": "", '
    '"doc_type_detail": "booklet|id_card"}} — an unreadable field is an empty '
    "string, never a guess.\n"
    "If it is a medical document: "
    '{"doc_type": "<analysis_form|conclusion|ultrasound_video|receipt|'
    'screenshot|document|other>", "fields": {"patient": "", "date": ""}, '
    '"structured": {…}} — put the whole reading in `structured`: every analysis '
    "table row as printed with its units and reference range, ultrasound sizes "
    "plus the conclusion word for word, a questionnaire's filled fields "
    "including handwriting.\n"
    "If it is not a document: "
    '{"doc_type": "<selfie|screenshot|other>", "fields": {"description": ""}, '
    '"structured": {"visible_text": ""}} — a short description plus ALL text '
    "visible in the picture, verbatim.\n"
    'If you cannot read it: {"doc_type": "unreadable", "fields": {}}.'
)

PERCEPTION_PROMPT_VIDEO = (
    "You are a watching eye. Describe EXACTLY what happens in the attached "
    "video in two or three sentences — who is on screen, what they do, whether "
    "a live person is present or the camera only shows objects, and any "
    "document that is shown. Then write down what is SAID, verbatim, in the "
    "language it is spoken. Never interpret, diagnose or judge. Reply with a "
    "single JSON object: "
    '{"doc_type": "<ultrasound_video|other|unreadable>", '
    '"fields": {"description": "", "speech": ""}}. '
    'If you cannot read it: {"doc_type": "unreadable", "fields": {}}.'
)


class DocType(StrEnum):
    """The canonical vision vocabulary — ONE home (lab-one Clarify C5).

    Deliberately NOT `libs.models.enums.FileCategory`: that is the 8-member
    GLANCE label the card shows a human, with no `selfie` and no `document`.
    This is the 10-token set the EYE emits and the lab matcher routes on.
    Conflating them silently mis-routes selfies and documents.
    """

    ANALYSIS_FORM = "analysis_form"
    CONCLUSION = "conclusion"
    ANKETA = "anketa"
    ULTRASOUND_VIDEO = "ultrasound_video"
    PASSPORT = "passport"
    SELFIE = "selfie"
    RECEIPT = "receipt"
    SCREENSHOT = "screenshot"
    DOCUMENT = "document"
    OTHER = "other"
    UNREADABLE = "unreadable"


# The LAB surface's perception layer (lab-one §4.11). Transcription-first like
# the manager contract, plus the typed fields `slot_matcher` consumes. The ONE
# reading-level judgment delegated to the eye is `names_pathology` — whether the
# form's own words call a value out of range; everything else is copying.
#
# `doc_type_detail` on the passport branch: `booklet` = the paper booklet,
# INCLUDING international passports; `id_card` = the plastic card. The ambiguous
# `international` label collapses into `booklet` at the vocabulary level — a
# writer-side narrowing, safe because no reader ever keyed on it (G4).
LAB_PERCEPTION_PROMPT = (
    "You are a reading eye for a laboratory. Transcribe EXACTLY what is printed "
    "or shown in the attached file. Never interpret, diagnose, judge or add "
    "anything that is not there. Dates are ISO YYYY-MM-DD; every other value is "
    "copied AS PRINTED, in the script it is printed in. Reply with a single "
    "JSON object.\n"
    "Always include: "
    '{"doc_type": "<analysis_form|conclusion|anketa|ultrasound_video|passport|'
    'selfie|receipt|screenshot|document|other|unreadable>", '
    '"patient_name": "<the name printed on the form, exactly>", '
    '"patient_date_of_birth": "<the patient\'s birthdate as printed, or omit>", '
    '"form_date": "<the form\'s own date>"}.\n'
    "The patient name is GRADED and GROUNDED, never guessed: also return "
    '{"patient_name_confidence": "<clear|partial|illegible>", '
    '"patient_name_evidence": "<the exact characters you see, verbatim>"}. '
    "clear = printed or plainly legible; partial = handwritten/damaged but "
    "readable with effort; illegible = do not trust your own reading. A name "
    "you cannot support with an evidence span is left EMPTY with confidence "
    "illegible — inventing a plausible name from cursive is the one "
    "unforgivable answer.\n"
    "Anything printed on the file that no field above covers goes into the "
    'pocket, never dropped: {"extra_text": "<the remaining printed text, '
    'verbatim>", "extra_fields": [{"label": "<as printed>", '
    '"value": "<as printed>"}]}.\n'
    "If it is an analysis form or a conclusion, also include: "
    '{"analyses": [{"name": "<the analysis name AS PRINTED>", '
    '"rows": [{"name": "", "value": "", "unit": "", "reference": "", '
    '"flag": "<the out-of-range mark as printed, or empty>"}]}], '
    '"conclusion_text": "", "recommendation_text": "", '
    '"names_pathology": "<yes|no>", '
    '"blood_group": "<the printed group, or omit>", '
    '"afc_counts_present": "<yes|no>"}.\n'
    "`names_pathology` is yes ONLY when the form itself marks a value out of "
    "its own printed reference range, or its written conclusion says so. It is "
    "never your own opinion about a number.\n"
    "If it is ANY page of a clinic QUESTIONNAIRE about the person — an anketa — "
    'reply {"doc_type": "anketa"} plus the always-include fields; every filled '
    "question and answer goes into `extra_fields` as printed. Also include "
    '{"anketa_page_kind": "<header|question|trailer>", "anketa_page_no": <the '
    "page number PRINTED on the sheet, as a number — omit when none is "
    "printed>}. Clinics use "
    "different layouts; an anketa page is recognised by its CONTENT, and it "
    "comes in three shapes, ALL of them anketa:\n"
    "- a HEADER page: a questionnaire title and personal fields (full name, "
    "date of birth, address, phone), filled by hand or typed;\n"
    "- a QUESTION page: printed personal/medical-history questions with "
    "handwritten or typed answers — NOT a lab result table with measured "
    "values, units and reference ranges;\n"
    "- a TRAILER page: a mostly BLANK sheet carrying only a printed "
    "responsibility/consent declaration that refers to the questionnaire "
    "itself, a name line and a signature. A nearly empty page with such a "
    'printed declaration and a signature IS an anketa page — never "other".\n'
    "If it is an ultrasound — a recording OR a written conclusion — also "
    "include: "
    '{"organs": ["<EVERY organ the recording or conclusion covers, AS '
    "NAMED in the file — e.g. pelvis, kidneys and bladder, thyroid, "
    'breast, abdomen>"]} — one combined recording lists them ALL.\n'
    "If it is a passport or ID card: "
    '{"doc_type": "passport", "fields": {"surname": "", "given_name": "", '
    '"patronymic": "", "dob": "", "passport_no": "", "expiry_date": "", '
    '"doc_type_detail": "booklet|id_card"}} — an unreadable field is an empty '
    "string, never a guess.\n"
    "If it is not a document: "
    '{"doc_type": "<selfie|screenshot|other>", "visible_text": "<ALL text '
    'visible in the picture, verbatim>"}.\n'
    'If you cannot read it: {"doc_type": "unreadable"}.'
)


def perception_prompt_for(mime: str, *, surface: Surface | None = None) -> str:
    """The perception prompt for a file's mime and the reading SURFACE.

    `surface` is keyword-with-a-default on purpose: the manager call sites pass
    one positional argument and must keep working (lab-one Clarify C10). The
    mime branch that matters is video vs everything else (a PDF scan is read as
    a picture); the lab reads its own contract for BOTH."""
    if surface is Surface.LAB_OPERATOR:
        return LAB_PERCEPTION_PROMPT
    if mime.startswith("video/"):
        return PERCEPTION_PROMPT_VIDEO
    return PERCEPTION_PROMPT_IMAGE


def _text() -> types.Schema:
    return types.Schema(type=types.Type.STRING)


def _lab_schema() -> types.Schema:
    """The LAB surface's response schema — a STRICT CORE plus a FREE POCKET
    (queue §8, owner 2026-08-05).

    **A Gemini response schema is EXHAUSTIVE.** This list is therefore not
    documentation — it is the set of fields the eye is still ALLOWED to return.
    Adding a consumer field WITHOUT adding it here silently blinds that
    consumer: the field comes back empty and the consumer reads the silence as
    «not printed on this form». That is exactly how the lab broke live on
    2026-08-04, when the schema declared `doc_type` alone and every file
    escalated as «unknown_whose» (`fe9a3c383` → reverted `2f5398eae`).

    The CORE is every field `apps/lab/services/slot_matcher.py` consumes — they
    are identical across laboratories, because they are medicine, not
    stationery. The POCKET (`extra_text` + `extra_fields`) absorbs everything
    we did not foresee — letterheads, stamps, a section a future lab prints and
    today's does not — so a NEW laboratory needs no schema change to be read.
    Only a field the code wants to ACT on is ever promoted into the core.

    `doc_type` alone is REQUIRED: a passport prints no analyses, and an
    analysis form prints no passport number. Requiring more would force the eye
    to invent what a file does not carry."""
    row = types.Schema(
        type=types.Type.OBJECT,
        properties={
            "name": _text(),
            "value": _text(),
            "unit": _text(),
            "reference": _text(),
            "flag": _text(),
            # ADVISORY, re-validated by `parameter_from_row` — declared so the
            # eye MAY send them; never required, never trusted as sent.
            "ref_version": _text(),
            "extraction_confidence": _text(),
        },
    )
    return types.Schema(
        type=types.Type.OBJECT,
        properties={
            "doc_type": types.Schema(
                type=types.Type.STRING, enum=[m.value for m in DocType]
            ),
            "patient_name": _text(),
            # Eye honesty on the WEAKEST field (industry: names are the least
            # trustworthy identity signal; vision models invent plausible names
            # from cursive — documented failure mode). The name is graded and
            # grounded: `clear` = printed/legible; `partial` = handwritten or
            # damaged but readable with effort; `illegible` = do not trust.
            # `patient_name_evidence` is the verbatim span the eye actually
            # sees — a name without evidence is a guess, and the matcher
            # treats non-clear names as absent.
            "patient_name_confidence": types.Schema(
                type=types.Type.STRING, enum=["clear", "partial", "illegible"]
            ),
            "patient_name_evidence": _text(),
            # lab-dob-cross-check: the cheap second signature that separates two
            # girls whose names sit inside the matcher's one-edit band.
            "patient_date_of_birth": _text(),
            "form_date": _text(),
            "analyses": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "name": _text(),
                        "rows": types.Schema(type=types.Type.ARRAY, items=row),
                    },
                ),
            ),
            # Ultrasound per-organ (owner 2026-08-07): every organ a recording or a
            # conclusion covers — ONE combined video names them all, five
            # separate videos name one each. The matcher fans them into us_*
            # slots; absent for every non-ultrasound file.
            "organs": types.Schema(type=types.Type.ARRAY, items=_text()),
            # The anketa page stamp (owner 2026-08-17): the sheet's shape and
            # the page number PRINTED on it — journaled at slotting so the
            # doctor delivery lays the листы in true order, not upload order.
            "anketa_page_kind": types.Schema(
                type=types.Type.STRING, enum=["header", "question", "trailer"]
            ),
            "anketa_page_no": types.Schema(type=types.Type.INTEGER),
            "conclusion_text": _text(),
            "recommendation_text": _text(),
            "names_pathology": _text(),
            "blood_group": _text(),
            "afc_counts_present": _text(),
            # The passport branch of the same prompt (`fields`) and the
            # not-a-document branch (`visible_text`).
            "fields": types.Schema(
                type=types.Type.OBJECT,
                properties={name: _text() for name in PASSPORT_FIELDS},
            ),
            "visible_text": _text(),
            # THE FREE POCKET.
            "extra_text": _text(),
            "extra_fields": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(
                    type=types.Type.OBJECT,
                    properties={"label": _text(), "value": _text()},
                ),
            ),
        },
        required=["doc_type"],
    )


def perception_schema_for(mime: str, *, surface: Surface | None = None) -> types.Schema:
    """The response schema constraining the eye's JSON (lab-one §4.23).

    The LAB surface gets the strict-core-plus-pocket schema above. Every OTHER
    surface keeps the one-field shape: only `doc_type` is ENUM-constrained —
    that is the field a consumer routes on, and the one whose drift silently
    mis-routes a file — and everything else stays free-form because it is
    transcription, which constraining would make the eye drop."""
    del mime  # the lab reads its own contract for BOTH pictures and video.
    if surface is Surface.LAB_OPERATOR:
        return _lab_schema()
    return types.Schema(
        type=types.Type.OBJECT,
        properties={
            "doc_type": types.Schema(
                type=types.Type.STRING, enum=[m.value for m in DocType]
            )
        },
        required=["doc_type"],
    )
