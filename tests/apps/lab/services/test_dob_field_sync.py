"""Tri-sync guard: the field the matcher reads must be DECLARED in the eye's
response schema. A field asked for but not declared comes back empty, and the
DOB insurance silently does not exist (lab-acceptance-queue §8)."""

from __future__ import annotations

from apps.lab.services.slot_matcher import DOB_FIELD
from libs.models.enums import Surface
from libs.vision.prompt import LAB_PERCEPTION_PROMPT, perception_schema_for


def test_the_dob_field_is_declared_in_the_lab_response_schema() -> None:
    schema = perception_schema_for("image/jpeg", surface=Surface.LAB_OPERATOR)
    declared = sorted((schema.properties or {}).keys())
    assert DOB_FIELD in declared, (
        f"{DOB_FIELD} is not in the lab response schema {declared} — a Gemini "
        "response schema is EXHAUSTIVE, so the eye would return nothing for it"
    )


def test_the_dob_field_is_asked_for_in_the_lab_prompt() -> None:
    assert DOB_FIELD in LAB_PERCEPTION_PROMPT
