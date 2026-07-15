"""ф5 G9: the doctor brain ↔ code interface tokens cannot drift apart.

Source-greps (testing.md §27), not model runs: every token the brain shares with
the code — the tool name, its argument spellings, the parsed markers and the
injected directive label — must appear in the brain files byte-identical to the
constant the code parses. A silent rename on either side is what this test exists
to catch (the brain would keep calling a tool that no longer exists).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from apps.doctor.mcp_tools import _RESPONSE_SCHEMA
from libs.flows.brain_dialog import CONFIRM_SENTINEL, SILENT_PREFIX, TOAST_PREFIX

_REPO = Path(__file__).resolve().parents[3]
_BRAIN_DIR = _REPO / "ai" / "surfaces" / "doctor-operator"
_CLAUDE_MD = _BRAIN_DIR / "CLAUDE.md"
_VERDICT_RULE = _BRAIN_DIR / ".claude" / "rules" / "1-verdict.md"


def _brain_text() -> str:
    return "\n".join(
        p.read_text(encoding="utf-8") for p in (_CLAUDE_MD, _VERDICT_RULE)
    )


def test_the_brain_bundle_exists() -> None:
    assert _CLAUDE_MD.is_file(), "the doctor-operator brain has no CLAUDE.md"
    assert _VERDICT_RULE.is_file(), "the verdict-discipline rule file is missing"


def test_tool_name_matches_the_registered_tool() -> None:
    assert "record_response" in _brain_text()


@pytest.mark.parametrize("arg", sorted(_RESPONSE_SCHEMA["properties"]))
def test_every_tool_argument_is_spelled_as_the_schema_spells_it(arg: str) -> None:
    # The brain names the args it must fill; a rename in the schema without a
    # rename in the brain would have the model send a key the tool drops.
    assert arg in _brain_text(), f"the brain never names the `{arg}` argument"


def test_markers_match_the_engine_constants() -> None:
    text = _brain_text()
    assert SILENT_PREFIX in text  # [[SILENT:
    assert CONFIRM_SENTINEL in text  # [[CONFIRM]]
    assert TOAST_PREFIX in text  # [[TOAST:


def test_output_language_label_matches_the_injected_directive() -> None:
    # The engine prepends `OUTPUT-LANGUAGE: {lang}` to every prompt
    # (brain_dialog.feed_input) — the brain refers to that label verbatim.
    engine_src = (_REPO / "libs" / "flows" / "brain_dialog.py").read_text(
        encoding="utf-8"
    )
    assert "OUTPUT-LANGUAGE: " in engine_src
    assert "OUTPUT-LANGUAGE" in _brain_text()


def test_the_three_verdict_kinds_are_named_exactly_as_the_event_stores_them() -> None:
    text = _brain_text()
    for kind in ("approved", "cure_first", "rejected"):
        assert kind in text, f"the brain never names the `{kind}` verdict kind"


def test_rebuild_directive_matches_the_engine_preamble() -> None:
    # ф5а: the brain's REBUILD instruction ↔ the engine's REBUILD_LINE preamble.
    from libs.flows.topic_turns import REBUILD_LINE

    assert REBUILD_LINE.startswith("REBUILD:")
    assert "REBUILD:" in _brain_text()


def test_id_citation_tag_shape_is_pinned() -> None:
    # `speaker_prefix` emits the `[HH:MM #id]` tag; the brain names the #id it
    # must cite in `record_response` — pin both sides byte-identical.
    speakers_src = (
        _REPO / "apps" / "doctor" / "services" / "speakers.py"
    ).read_text(encoding="utf-8")
    assert "#{message_id}" in speakers_src
    assert "#id" in _brain_text()


def test_speaker_role_vocabulary_is_pinned_to_the_enum() -> None:
    # ф5а (owner 2026-07-15): the ROLE-prefix vocabulary is the SpeakerRole enum
    # (English values) — the brain must name every role byte-identically, or it
    # would mis-read who is speaking.
    from apps.doctor.models.enums import SpeakerRole

    text = _brain_text()
    for role in SpeakerRole:
        assert f"`{role.value}`" in text, f"brain never names the `{role.value}` role"
