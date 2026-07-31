"""The shared vision-extraction preamble (fix-4 §4.5а / §3.5 PLACE rule 1).

One constant, TWO consumers — the Gemini eye (`gemini_reader.py`) and the
Claude eye (`claude_reader.py`). Grill §5.3b: the preamble existed only in
the Gemini eye and its absence made every successful Claude read parse as
`unreadable` — a third eye (or a prompt refactor) must not drop it again,
so both eyes import THIS name.
"""

from __future__ import annotations

from typing import Final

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


def perception_prompt_for(mime: str) -> str:
    """The perception prompt for a file's mime — the ONLY branch that matters is
    video vs everything else (a PDF scan is read as a picture)."""
    if mime.startswith("video/"):
        return PERCEPTION_PROMPT_VIDEO
    return PERCEPTION_PROMPT_IMAGE
