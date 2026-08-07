"""Both eyes name the SAME doc_type set (fix-1 §4.5A). The Gemini in-prompt
literal and the Claude fallback's brain (document-reader CLAUDE.md) must carry
the identical 10-token vocabulary, or classification silently diverges by eye."""

import re
from pathlib import Path

CANON = (
    "analysis_form|conclusion|anketa|ultrasound_video|passport|selfie|receipt|"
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


def test_perception_prompts_stay_inside_the_canonical_vocabulary() -> None:
    # A doc_type the eye can emit but nothing downstream knows is a silent
    # mis-route; the perception prompts may only name canonical tokens.
    # lab-one Clarify C10: the LAB prompt JOINS the walked tuple — a new
    # perception prompt outside it would be completely unguarded.
    from libs.vision.prompt import (
        LAB_PERCEPTION_PROMPT,
        PERCEPTION_PROMPT_IMAGE,
        PERCEPTION_PROMPT_VIDEO,
    )

    canonical = set(CANON.split("|"))
    for prompt in (
        PERCEPTION_PROMPT_IMAGE,
        PERCEPTION_PROMPT_VIDEO,
        LAB_PERCEPTION_PROMPT,
    ):
        tokens = re.findall(r'"doc_type":\s*"([^"]+)"', prompt)
        assert tokens, "the prompt must name doc_type at all"
        for token in tokens:
            for member in token.strip("<>").split("|"):
                assert member in canonical, member


def test_the_doc_type_enum_is_the_canonical_set() -> None:
    """lab-one C5: `DocType` is the ONE typed home of the eye's vocabulary —
    it must not drift from the literal the prompts carry."""
    from libs.vision.prompt import DocType

    assert [m.value for m in DocType] == CANON.split("|")


def test_doc_type_is_not_the_glance_label() -> None:
    """C5 again, from the other side: `FileCategory` is the 8-member label the
    CARD shows a human. Routing on it would mis-file selfies and documents."""
    from libs.models.enums import FileCategory
    from libs.vision.prompt import DocType

    assert {m.value for m in DocType} != {m.value for m in FileCategory}
    assert "selfie" not in {m.value for m in FileCategory}
