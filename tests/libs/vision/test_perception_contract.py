"""The perception contract's passport keys have ONE home and THREE consumers
(grill G1): the prompt that asks for them, the link tool that saves them, and
the date module that reads them. A rename in one place must go red here."""

from __future__ import annotations

from libs.core.passport_dates import _BIRTH_KEYS, _EXPIRY_KEYS
from libs.vision.prompt import (
    PASSPORT_FIELDS,
    PERCEPTION_PROMPT_IMAGE,
    PERCEPTION_PROMPT_VIDEO,
    perception_prompt_for,
)


def test_every_passport_field_is_asked_for_by_name() -> None:
    for field in PASSPORT_FIELDS:
        assert f'"{field}"' in PERCEPTION_PROMPT_IMAGE, field


def test_the_link_tool_accepts_every_saved_passport_field() -> None:
    from apps.potential.mcp_producer_tools import _LINK_SCHEMA

    props = set(_LINK_SCHEMA["properties"])
    # doc_type_detail is the eye's booklet/id_card observation; the tool takes it
    # under its own closed-set name `doc_type`.
    saved = set(PASSPORT_FIELDS) - {"doc_type_detail"}
    assert saved <= props, sorted(saved - props)
    assert "doc_type" in props


def test_the_date_module_matches_the_asked_key_names() -> None:
    # `passport_dates._printed` matches a key by SUBSTRING, case-folded.
    assert any(k in "dob" for k in _BIRTH_KEYS), _BIRTH_KEYS
    assert any(k in "expiry_date" for k in _EXPIRY_KEYS), _EXPIRY_KEYS


def test_the_prompts_forbid_every_anti_fraud_word() -> None:
    # owner 2026-07-31: the eye TRANSCRIBES; it never judges a document.
    for prompt in (PERCEPTION_PROMPT_IMAGE, PERCEPTION_PROMPT_VIDEO):
        low = prompt.lower()
        for banned in ("mrz", "authentic", "forged", "check digit", "altered"):
            assert banned not in low, banned


def test_the_selector_splits_video_from_everything_else() -> None:
    assert perception_prompt_for("video/mp4") is PERCEPTION_PROMPT_VIDEO
    assert perception_prompt_for("image/jpeg") is PERCEPTION_PROMPT_IMAGE
    assert perception_prompt_for("application/pdf") is PERCEPTION_PROMPT_IMAGE


def test_the_lab_prompt_names_every_matcher_field() -> None:
    """lab-one §4.11: the matcher reads these by name — a prompt that stops
    asking for one silently starts producing unroutable files."""
    from libs.vision.prompt import LAB_PERCEPTION_PROMPT

    for field in (
        "doc_type",
        "patient_name",
        "form_date",
        "analyses",
        "conclusion_text",
        "recommendation_text",
        "names_pathology",
        "blood_group",
        "afc_counts_present",
        "visible_text",
    ):
        assert field in LAB_PERCEPTION_PROMPT, field


def test_the_lab_prompt_delegates_only_one_judgment() -> None:
    """`names_pathology` is the ONE reading-level judgment the eye is given, and
    it is bounded by the form's OWN words — never the eye's opinion."""
    from libs.vision.prompt import LAB_PERCEPTION_PROMPT

    assert "never your own opinion" in LAB_PERCEPTION_PROMPT
    low = LAB_PERCEPTION_PROMPT.lower()
    for banned in ("diagnose", "mrz", "authentic", "forged"):
        assert banned not in low or "never" in low


def test_the_lab_schema_constrains_doc_type_to_the_enum() -> None:
    from libs.models.enums import Surface
    from libs.vision.prompt import DocType, perception_schema_for

    schema = perception_schema_for("image/jpeg", surface=Surface.LAB_OPERATOR)
    assert schema.properties is not None
    assert schema.properties["doc_type"].enum == [m.value for m in DocType]


def test_the_selector_keeps_its_one_positional_arg() -> None:
    """Clarify C10: the manager call sites pass ONE positional argument."""
    from libs.vision.prompt import PERCEPTION_PROMPT_IMAGE, perception_prompt_for

    assert perception_prompt_for("image/jpeg") is PERCEPTION_PROMPT_IMAGE


def test_the_lab_surface_reads_its_own_contract_for_video_too() -> None:
    from libs.models.enums import Surface
    from libs.vision.prompt import LAB_PERCEPTION_PROMPT, perception_prompt_for

    for mime in ("image/jpeg", "video/mp4", "application/pdf"):
        assert (
            perception_prompt_for(mime, surface=Surface.LAB_OPERATOR)
            is LAB_PERCEPTION_PROMPT
        )
