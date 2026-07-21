"""The shared vision-extraction preamble (fix-4 §4.5а / §3.5 PLACE rule 1).

One constant, TWO consumers — the Gemini eye (`gemini_reader.py`) and the
Claude eye (`claude_reader.py`). Grill §5.3b: the preamble existed only in
the Gemini eye and its absence made every successful Claude read parse as
`unreadable` — a third eye (or a prompt refactor) must not drop it again,
so both eyes import THIS name.
"""

from __future__ import annotations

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
