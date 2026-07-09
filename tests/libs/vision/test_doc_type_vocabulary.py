"""Both eyes name the SAME doc_type set (fix-1 §4.5A). The Gemini in-prompt
literal and the Claude fallback's brain (document-reader CLAUDE.md) must carry
the identical 10-token vocabulary, or classification silently diverges by eye."""

from pathlib import Path

CANON = (
    "analysis_form|conclusion|ultrasound_video|passport|selfie|receipt|"
    "screenshot|document|other|unreadable"
)


def test_gemini_prompt_carries_the_canonical_set() -> None:
    from libs.vision.prompt import NEUTRAL_VISION_PROMPT

    assert (
        '"<analysis_form|conclusion|ultrasound_video|passport|selfie|receipt|'
        'screenshot|document|other|unreadable>"' in NEUTRAL_VISION_PROMPT
    )


def test_document_reader_brain_carries_the_canonical_set() -> None:
    brain = Path("ai/mcp/document-reader/CLAUDE.md").read_text()
    canonical_line = " · ".join(CANON.split("|"))
    assert canonical_line in brain
