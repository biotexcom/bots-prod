"""ф5 G9 / f7 T13: the doctor brain ↔ code interface tokens cannot drift apart.

Source-greps (testing.md §27), not model runs: every token the brain shares with
the code — tool names, argument spellings, parsed markers, injected directive
labels, the STATE line labels and the decision vocabulary — must appear in the
brain files byte-identical to the constant the code parses or emits. A silent
rename on either side is what this test exists to catch (the brain would keep
calling a tool that no longer exists, or mis-read a STATE line it was never
taught).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from apps.doctor.mcp_tools import _RESPONSE_SCHEMA
from apps.doctor.mcp_tools_decision import _DECISION_SCHEMA
from apps.doctor.mcp_tools_observer import (
    _PROPOSE_RELAY_SCHEMA,
    _READ_CASE_FILE_SCHEMA,
)
from libs.flows.brain_markers import (
    CONFIRM_SENTINEL,
    SILENT_PREFIX,
    TOAST_PREFIX,
)
from libs.flows.observer_proposals import (
    STATE_LABEL_OPEN_QUESTIONS,
    STATE_LABEL_PENDING,
    STATE_LABEL_RECENT_RELAYS,
)

_REPO = Path(__file__).resolve().parents[3]
_BRAIN_DIR = _REPO / "ai" / "surfaces" / "doctor-operator"
_CLAUDE_MD = _BRAIN_DIR / "CLAUDE.md"
_OBSERVER_RULE = _BRAIN_DIR / ".claude" / "rules" / "1-observer.md"

_NEW_TOOLS: dict[str, dict[str, Any]] = {
    "propose_relay": _PROPOSE_RELAY_SCHEMA,
    "read_case_file": _READ_CASE_FILE_SCHEMA,
    "record_decision": _DECISION_SCHEMA,
}


def _new_tool_arg_params() -> list[Any]:
    # f8a T15 + f8b T11 landed the brain text for every new tool arg (incl.
    # `captured_file_id`), so the strict-xfail pins are gone — every arg must
    # now be spelled in the brain.
    pairs = sorted(
        (tool, arg)
        for tool, schema in _NEW_TOOLS.items()
        for arg in schema["properties"]
    )
    return [pytest.param(tool, arg) for tool, arg in pairs]


def _brain_text() -> str:
    return "\n".join(
        p.read_text(encoding="utf-8") for p in (_CLAUDE_MD, _OBSERVER_RULE)
    )


def test_the_brain_bundle_exists() -> None:
    assert _CLAUDE_MD.is_file(), "the doctor-operator brain has no CLAUDE.md"
    assert _OBSERVER_RULE.is_file(), "the observer-discipline rule file is missing"


def test_tool_name_matches_the_registered_tool() -> None:
    assert "record_response" in _brain_text()


# fix-1 F2-59: the composed-summary args ship with their BELT (the tool refuses
# a bare approved verdict without them); the brain text teaching them landed at
# fix-6 (§TEXTS-T1 `record_response`), so the set is EMPTY and every schema
# argument is bound. SHRINK-ONLY: a name never returns to this set.
_BRAIN_PENDING_ARGS: frozenset[str] = frozenset()


@pytest.mark.parametrize("arg", sorted(_RESPONSE_SCHEMA["properties"]))
def test_every_tool_argument_is_spelled_as_the_schema_spells_it(arg: str) -> None:
    # The brain names the args it must fill; a rename in the schema without a
    # rename in the brain would have the model send a key the tool drops.
    if arg in _BRAIN_PENDING_ARGS:
        pytest.skip(f"`{arg}` is taught at the Conveyor-5 polygon (F2-59 belt)")
    assert arg in _brain_text(), f"the brain never names the `{arg}` argument"


@pytest.mark.parametrize(("tool", "arg"), _new_tool_arg_params())
def test_new_tool_names_and_args_are_spelled(tool: str, arg: str) -> None:
    # f7: the three observer tools + EVERY property of their input schemas.
    text = _brain_text()
    assert tool in text, f"the brain never names the `{tool}` tool"
    assert arg in text, f"the brain never names `{tool}`'s `{arg}` argument"


def test_the_self_report_line_is_taught() -> None:
    # owner 2026-07-28: the self-report belt. The brain must NAME the marker and
    # both fields — the Stop-time guard parses exactly these keys, so a rename
    # on either side silently disarms the belt.
    # The duty itself moved to `ai/common/rules/self-report.md` (owner
    # 2026-07-28 — shared by both group surfaces, one home). The bundle keeps
    # only its own `travels_out` cases and CITES the shared section.
    shared = (_REPO / "ai" / "common" / "rules" / "self-report.md").read_text(
        encoding="utf-8"
    )
    for token in ("[[SELF:", '"rests_on"', '"travels_out"'):
        assert token in shared, f"the shared rule never names `{token}`"
    assert "«Self-report»" in _brain_text(), "the brain stopped citing the rule"


def test_press_class_vocabulary_pinned() -> None:
    # f8a §4.1: the relay press-class vocabulary is the PressClass enum
    # (English values) — the brain names each byte-identically.
    from libs.flows.observer_proposals import PressClass

    text = _brain_text()
    for m in PressClass:
        assert f"`{m.value}`" in text, f"brain never names the `{m.value}` class"


def test_decision_kind_vocabulary_pinned() -> None:
    # f7 §4.5: the matrix vocabulary is the DecisionKind enum (English values).
    from apps.doctor.services.decision_rights import DecisionKind

    # fix-6 T5b: the DONOR_ANSWER exclusion is GONE with the member itself —
    # every DecisionKind the engine holds is now named by the brain.
    named_kinds = set(DecisionKind)
    text = _brain_text()
    for k in named_kinds:
        assert f"`{k.value}`" in text, f"brain never names the `{k.value}` kind"


def test_state_line_labels_pinned() -> None:
    # f7 §4.2: the three code-composed STATE lines — byte-identical to the
    # labels `build_observer_state_lines` emits (module constants, not re-typed).
    text = _brain_text()
    for label in (
        STATE_LABEL_PENDING,
        STATE_LABEL_OPEN_QUESTIONS,
        STATE_LABEL_RECENT_RELAYS,
    ):
        assert label in text, f"the brain never names the `{label}` STATE line"


def test_answers_ref_token_shape_pinned() -> None:
    # f7 locked rule 7: answering an open question copies the token VERBATIM —
    # the brain must name the arg and both token prefix chars.
    text = _brain_text()
    assert "answers_ref" in text
    assert "[p" in text, "the brain never shows the [p<id>] token prefix"
    assert "[m" in text, "the brain never shows the [m<id>] token prefix"


def test_voice_prefix_pinned() -> None:
    # f7 §4.13: a transcribed voice line arrives prefixed — the brain must know
    # the prefix byte-identical to the constant the media handler prepends.
    from libs.vision.transcribe import VOICE_TRANSCRIPT_PREFIX

    assert VOICE_TRANSCRIPT_PREFIX in _brain_text()


def test_silent_reason_is_mandatory_default() -> None:
    # f7 §4.1: [[SILENT: <reason>]] is the DEFAULT reply type — kept pinned.
    assert SILENT_PREFIX in _brain_text()


def test_markers_match_the_engine_constants() -> None:
    text = _brain_text()
    assert SILENT_PREFIX in text  # [[SILENT:
    assert CONFIRM_SENTINEL in text  # [[CONFIRM]]
    assert TOAST_PREFIX in text  # [[TOAST:


def test_guess_first_principle_present() -> None:
    # f8b T12: the guess-first / at-most-one-question principle rides the doctor
    # bundle (edit safety net; the belt grades the behaviour).
    assert "Guess the outcome first" in _brain_text()


def test_file_reference_tokens_match_the_code(_brain: None = None) -> None:
    # f8b §4.9: the brain names the CODE-resolved reply-file suffix and the
    # bare-file marker byte-identically to the constants the code emits, so a
    # rename on either side is a RED test.
    from libs.files.markers import FILE_MARKER_PREFIX

    text = _brain_text()
    # the reply→file INPUT suffix prefix (reply_ref_suffix in delivered_refs.py)
    assert "(reply to: file " in text
    # the bare-file glance marker prefix
    assert FILE_MARKER_PREFIX in text  # [file
    # the deep-read captured-file arg + the decision-basis FACTS key
    assert "captured_file_id" in text
    assert "evidence_file_nos" in text


def test_output_language_label_matches_the_injected_directive() -> None:
    # The engine prepends `OUTPUT-LANGUAGE: {lang}` to every prompt
    # (brain_dialog.feed_input) — the brain refers to that label verbatim.
    engine_src = (_REPO / "libs" / "flows" / "brain_dialog.py").read_text(
        encoding="utf-8"
    )
    assert "OUTPUT-LANGUAGE: " in engine_src
    assert "OUTPUT-LANGUAGE" in _brain_text()


# fix-4 F2-67: the engine gained `preliminary_approved`; the doctor brain was
# taught it at fix-6 (§TEXTS-T1 «The four verdict kinds»), so the set is EMPTY
# and every DoctorVerdictKind is bound. Shrink-only: a kind never returns here.
_VERDICT_KIND_PENDING: frozenset[str] = frozenset()


def test_every_verdict_kind_is_named_or_pending_at_the_polygon() -> None:
    from libs.doctor_link import DoctorVerdictKind

    text = _brain_text()
    for kind in DoctorVerdictKind:
        if kind.value in _VERDICT_KIND_PENDING:
            continue
        assert kind.value in text, f"the brain never names the `{kind.value}` kind"


def test_rebuild_directive_matches_the_engine_preamble() -> None:
    # ф5а: the brain's REBUILD instruction ↔ the engine's REBUILD_LINE preamble.
    from libs.flows.topic_turns import REBUILD_LINE

    assert REBUILD_LINE.startswith("REBUILD:")
    assert "REBUILD:" in _brain_text()


def test_id_citation_tag_shape_is_pinned() -> None:
    # `speaker_prefix` emits the `[HH:MM #id]` tag; the brain names the #id it
    # must cite in `record_response` — pin both sides byte-identical.
    speakers_src = (_REPO / "apps" / "doctor" / "services" / "speakers.py").read_text(
        encoding="utf-8"
    )
    assert "#{message_id}" in speakers_src
    assert "#id" in _brain_text()


def test_speaker_role_vocabulary_is_pinned_to_the_enum() -> None:
    # ф5а (owner 2026-07-15): the ROLE-prefix vocabulary is the SpeakerRole enum
    # (English values) — the brain must name every role byte-identically, or it
    # would mis-read who is speaking.
    from apps.doctor.models.enums import SpeakerRole

    # F2-45: LAB_OPERATOR exists for the speech composer's icon map; the doctor
    # speaker prefix can never emit it (resolve_speaker returns doctor-group
    # roles only), so the doctor brain has no duty to name it.
    prefix_roles = set(SpeakerRole) - {SpeakerRole.LAB_OPERATOR}
    text = _brain_text()
    for role in prefix_roles:
        assert f"`{role.value}`" in text, f"brain never names the `{role.value}` role"


# fix-6 T3b (owner 2026-07-28): «в мозгах не будет русского текста». The pin now
# covers EVERY brain bundle plus the shared fragments, so the order is
# hook-enforced rather than remembered. Three exemptions, each DATA not prose:
_ENGLISH_EXEMPT_FILES: dict[str, frozenset[str]] = {
    # the locked RU/UZ OUTPUT vocabulary table (brain-template Hard rule 1 —
    # DNT terms pass verbatim from the locked table)
    "potential-normalizer": frozenset({"2-glossary.md"}),
    "doctor-operator": frozenset(),
    "lab-operator": frozenset(),
}
# Cyrillic INPUT is the transliteration subject itself.
_COMMON_EXEMPT_FILES = frozenset({"uzbek-latin.md"})
# Markers the CODE injects verbatim: interface tokens, not prose. A brain line
# quoting one is a contract with its injector (`producer_dialog.py:344`), so it
# keeps its exact bytes — the brain-template's code-matched-token exception.
_INJECTED_MARKERS = ("[файл получен:",)


def _cyrillic_prose_lines(path: Path) -> list[tuple[int, str]]:
    import re

    cyrillic = re.compile(r"[Ѐ-ӿ]")
    return [
        (n, line)
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if cyrillic.search(line)
        and not any(marker in line for marker in _INJECTED_MARKERS)
    ]


def test_operator_brains_are_pure_english() -> None:
    # Owner 2026-07-16 (tightened live at f7 T13), widened to every bundle at
    # fix-6 T3b: zero Cyrillic PROSE — instructions, examples and fixed wordings
    # alike. Bilingual manager SKILLS stay outside this pin (owner-governed
    # separately) — they are user-facing surfaces, not brains.
    for surface, exempt in _ENGLISH_EXEMPT_FILES.items():
        bundle = _REPO / "ai" / "surfaces" / surface
        for path in sorted(bundle.rglob("*.md")):
            if path.name in exempt:
                continue
            hits = _cyrillic_prose_lines(path)
            assert not hits, f"Cyrillic in {path}: {hits[:3]}"


def test_shared_brain_rules_are_pure_english() -> None:
    # fix-6 T3b: the same order on the fragments EVERY surface loads.
    for path in sorted((_REPO / "ai" / "common" / "rules").glob("*.md")):
        if path.name in _COMMON_EXEMPT_FILES:
            continue
        hits = _cyrillic_prose_lines(path)
        assert not hits, f"Cyrillic in {path}: {hits[:3]}"
