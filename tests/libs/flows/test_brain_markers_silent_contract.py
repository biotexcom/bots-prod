"""The engine's SILENT contract, pinned (lab-one Clarify C2).

A `[[FACTS:]]` line does NOT survive a silent turn: with a bare
`[[SILENT:]]` the engine returns before `parse_reply_markers` ever runs, and
with FACTS+SILENT the facts line reads as a BODY, so the turn posts. Any
flow that needs facts without posting must NOT ride `run_topic_turn`.
"""

from __future__ import annotations

from libs.flows.brain_markers import parse_reply_markers, split_silent_line

_FACTS = (
    '[[FACTS: {"kind": "collected_summary", "composed_ru": "R", '
    '"composed_uz": "U"}]]'
)


def test_a_bare_silent_reply_has_an_empty_body() -> None:
    body, reason = split_silent_line("[[SILENT: nothing to say]]")
    assert body == ""
    assert reason == "nothing to say"


def test_facts_plus_silent_leaves_a_NON_empty_body() -> None:
    # The non-empty body is what makes the engine treat the turn as a POST.
    body, reason = split_silent_line(f"{_FACTS}\n[[SILENT: summary only]]")
    assert body.strip() == _FACTS
    assert reason == "summary only"


def test_facts_are_readable_only_by_parsing_the_raw_text() -> None:
    parsed = parse_reply_markers(f"{_FACTS}\n[[SILENT: summary only]]")
    assert parsed.facts is not None
    assert '"collected_summary"' in parsed.facts
    # …and the leftover body is the SILENT marker itself, which the display
    # path scrubs to empty — the reason a marker-only reply falls back to a
    # posted question instead of staying silent.
    assert parsed.body.strip() == "[[SILENT: summary only]]"
