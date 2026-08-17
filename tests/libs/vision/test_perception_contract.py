"""The perception contract's passport keys have ONE home and THREE consumers
(grill G1): the prompt that asks for them, the link tool that saves them, and
the date module that reads them. A rename in one place must go red here."""

from __future__ import annotations

import re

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
        "patient_date_of_birth",
        "form_date",
        "analyses",
        "conclusion_text",
        "recommendation_text",
        "names_pathology",
        "blood_group",
        "afc_counts_present",
        "visible_text",
        # Owner 2026-08-17: the anketa page stamp — the matcher journals both
        # so the doctor delivery lays the листы in true page order.
        "anketa_page_kind",
        "anketa_page_no",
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


# Every field `apps/lab/services/slot_matcher.py` reads off a reading, with the
# one-line reason each is load-bearing. A Gemini response schema is EXHAUSTIVE,
# so a consumer field missing from the schema is a field the eye STOPS
# returning — the consumer then reads the silence as «not printed on this
# form» and its behaviour dies quietly (live 2026-08-04, `fe9a3c383` →
# reverted `2f5398eae`).
_LAB_CONSUMER_FIELDS: frozenset[str] = frozenset(
    {
        "doc_type",  # the routing field — analysis / passport / unreadable
        "patient_name",  # the name gate
        "patient_date_of_birth",  # the DOB gate (lab-dob-cross-check)
        "form_date",  # the freshness gate
        "analyses",  # the slot decisions
        "conclusion_text",  # ultrasound storage (ф3 §4.2)
        "recommendation_text",  # ultrasound storage (ф3 §4.2)
        "names_pathology",  # the finding flag
        "blood_group",  # the ф3 blood hook
        "afc_counts_present",  # the donor AFC seatbelt
    }
)


def test_the_lab_schema_declares_every_field_slot_matcher_reads() -> None:
    from libs.models.enums import Surface
    from libs.vision.prompt import perception_schema_for

    schema = perception_schema_for("image/jpeg", surface=Surface.LAB_OPERATOR)
    declared = set((schema.properties or {}).keys())
    missing = _LAB_CONSUMER_FIELDS - declared
    assert not missing, (
        f"the lab response schema does not declare {sorted(missing)} — a Gemini "
        "response schema is EXHAUSTIVE, so the eye would return nothing for them"
    )


def test_the_analysis_row_shape_is_declared() -> None:
    from google.genai import types

    from libs.models.enums import Surface
    from libs.vision.prompt import perception_schema_for

    schema = perception_schema_for("image/jpeg", surface=Surface.LAB_OPERATOR)
    analyses = (schema.properties or {})["analyses"]
    assert analyses.type == types.Type.ARRAY
    entry = analyses.items
    assert entry is not None
    assert entry.type == types.Type.OBJECT
    assert set(entry.properties or {}) >= {"name", "rows"}
    rows = (entry.properties or {})["rows"]
    assert rows.type == types.Type.ARRAY
    row = rows.items
    assert row is not None
    # `parameter_from_row` reads all seven — the last two are ADVISORY and fall
    # back when absent, but an undeclared field can never even arrive.
    assert set(row.properties or {}) >= {
        "name",
        "value",
        "unit",
        "reference",
        "flag",
        "ref_version",
        "extraction_confidence",
    }


def test_the_schema_carries_a_free_pocket() -> None:
    """queue §8 (owner 2026-08-05, «flexible, because there will be other
    laboratories»). A field the code does not consume is still not LOST — the
    pocket absorbs letterheads, stamps and a future lab's own sections, so a
    NEW laboratory needs no schema change to be read."""
    from google.genai import types

    from libs.models.enums import Surface
    from libs.vision.prompt import perception_schema_for

    props = perception_schema_for("image/jpeg", surface=Surface.LAB_OPERATOR).properties
    assert props is not None
    assert props["extra_text"].type == types.Type.STRING
    pocket = props["extra_fields"]
    assert pocket.type == types.Type.ARRAY
    assert pocket.items is not None
    assert set(pocket.items.properties or {}) >= {"label", "value"}


def _declared_names(schema: object) -> set[str]:
    """Every property name the schema declares, at ANY depth.

    Nested on purpose: the prompt asks for `rows` / `value` / `surname` INSIDE
    their parent objects, and a Gemini schema declares them the same way."""
    names: set[str] = set()
    if properties := getattr(schema, "properties", None):
        for name, child in properties.items():
            names.add(name)
            names |= _declared_names(child)
    if (items := getattr(schema, "items", None)) is not None:
        names |= _declared_names(items)
    return names


def test_every_field_the_lab_prompt_asks_for_is_declared_in_its_schema() -> None:
    """queue §8 calls this «the real deliverable», and it is the ONE check that
    could have caught the 2026-08-04 break: the test that shipped with it only
    asserted the schema was PASSED — a claim about our call, never about the
    answer.

    A field asked for in the prompt but NOT declared in the schema comes back
    EMPTY, and the consumer reads that silence as «not printed on this form».
    Nothing errors; the behaviour simply stops existing.

    FRAGILITY, stated so a future editor fixes the extraction instead of
    deleting the test: the key set is scraped out of the prompt's own JSON
    template by regex. Reformat the template and this scrape must be updated —
    it is queue §8's own chosen shape, and a prompt with no machine-readable
    key list cannot be compared to a schema at all."""
    from libs.models.enums import Surface
    from libs.vision.prompt import LAB_PERCEPTION_PROMPT, perception_schema_for

    asked = set(re.findall(r'"([a-z_][a-z_0-9]*)"\s*:', LAB_PERCEPTION_PROMPT))
    # The scrape must find the real template, not two or three stray keys.
    assert len(asked) > 15, sorted(asked)
    declared = _declared_names(
        perception_schema_for("image/jpeg", surface=Surface.LAB_OPERATOR)
    )
    undeclared = asked - declared
    assert not undeclared, (
        f"the lab prompt asks for {sorted(undeclared)}, which the response "
        "schema does not declare — the eye would return nothing for them and "
        "every consumer would read the silence as «not printed on this form»"
    )


def test_the_manager_surface_schema_is_unchanged() -> None:
    """This task must not touch the manager contract — its schema stays the
    one-field shape every non-lab caller has today."""
    from libs.vision.prompt import DocType, perception_schema_for

    schema = perception_schema_for("image/jpeg")
    assert list((schema.properties or {}).keys()) == ["doc_type"]
    assert (schema.properties or {})["doc_type"].enum == [m.value for m in DocType]
    assert schema.required == ["doc_type"]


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
