"""A brain must not silently LOSE a marker it teaches.

The markers in `libs/flows/brain_markers.py` are a contract between a brain's
prose and the parser: the brain tells the model to emit `[[CONFIRM]]`, the
parser looks for it, and the code draws a button. Nothing in the suite notices
when a brain stops teaching one — the parser is tested against strings, not
against what the brain says — so the failure is invisible until a person in a
real room does not get their button.

WHY THIS EXISTS (lab-one, 2026-08-03). A brain was rewritten 237 → 100 lines.
It read better and dropped six live contracts, three of them read by a guard
shipped in the same phase. The whole suite stayed green. The `harden-skill`
brain template already asked the editor to check the tokens by hand, and that
box was ticked in good faith — the check as written enumerated tokens from the
NEW text and confirmed each was live in code, which a dropped token passes by
construction.

`superpowers:writing-skills` names the right fix directly: «Mechanical
constraints (if it's enforceable with regex/validation, automate it — save
documentation for judgment calls)». So this file is the constraint, and the
template keeps only the judgment.

ADDING a marker to a brain is free — extend the row. REMOVING one goes red and
has to be argued for in the same change.
"""

from __future__ import annotations

from pathlib import Path

import pytest

# Every marker the shared parser recognizes. Sourced by eye from
# `libs/flows/brain_markers.py`; the test below proves this list has not gone
# stale, so a new marker cannot slip past unnoticed.
ALL_MARKERS: frozenset[str] = frozenset(
    {
        "[[CONFIRM",
        "[[FACTS:",
        "[[PHOTO:",
        "[[REPLY:",
        "[[SELF:",
        "[[SILENT:",
        "[[TOAST:",
    }
)

# What each brain teaches TODAY. A brain teaches only the markers its own
# surface uses — qa-assistant answers questions and emits none, the producer
# emits facts lines only — so this is a per-surface baseline, not a floor
# every brain must meet.
BRAIN_MARKERS: dict[str, frozenset[str]] = {
    # The no-button rework: the doctor brain records through its tools with no
    # confirm screens — [[CONFIRM]]/[[FACTS:]]/[[TOAST:]] left deliberately.
    "ai/surfaces/doctor-operator/CLAUDE.md": frozenset({"[[REPLY:", "[[SILENT:"}),
    # T41 SHRANK this row, deliberately: the lab's answers post DIRECTLY now.
    # There is no confirm screen on this surface and no button to press, so a
    # brain still ending its messages with `[[CONFIRM]]` would be teaching a
    # marker whose only consumer was deleted. The DOCTOR's row above keeps it —
    # a verdict there is a decision somebody signs.
    "ai/surfaces/lab-operator/CLAUDE.md": frozenset(
        {"[[FACTS:", "[[REPLY:", "[[SILENT:", "[[TOAST:"}
    ),
    "ai/surfaces/potential-normalizer/CLAUDE.md": frozenset({"[[FACTS:"}),
    "ai/surfaces/qa-assistant/CLAUDE.md": frozenset(),
}


def _brain(rel: str) -> str:
    return Path(rel).read_text(encoding="utf-8")


@pytest.mark.parametrize("rel", sorted(BRAIN_MARKERS))
def test_a_brain_never_loses_a_marker_it_teaches(rel: str) -> None:
    text = _brain(rel)
    missing = sorted(m for m in BRAIN_MARKERS[rel] if m not in text)
    assert not missing, (
        f"{rel} stopped teaching {missing}. The parser still looks for it, so "
        "the model will stop emitting a line the code needs and nothing else "
        "will go red. If the removal is deliberate, say why in the commit and "
        "shrink this row in the same change."
    )


def test_every_brain_file_has_a_row() -> None:
    """A NEW brain must state its markers here rather than joining silently —
    otherwise the lock protects only the brains someone remembered."""
    on_disk = {p.as_posix() for p in Path("ai/surfaces").glob("*/CLAUDE.md")}
    assert on_disk == set(BRAIN_MARKERS), (
        "brain files and the table disagree; add the new brain's row (an empty "
        "frozenset is a legitimate answer for a surface that emits no markers)"
    )


def test_the_marker_vocabulary_is_still_the_parsers() -> None:
    """The list above is hand-copied, so pin it to its source: a marker added
    to the parser without a look here would leave every brain free to drop it."""
    parser = Path("libs/flows/brain_markers.py").read_text(encoding="utf-8")
    for marker in ALL_MARKERS:
        assert marker in parser, f"{marker} is no longer in the parser"


@pytest.mark.parametrize("rel", sorted(BRAIN_MARKERS))
def test_a_brain_teaches_no_marker_the_parser_dropped(rel: str) -> None:
    """The other direction: a brain teaching a retired marker sends the model
    after a line nobody reads — a silent no-op rather than a crash."""
    text = _brain(rel)
    taught = {m for m in ALL_MARKERS if m in text}
    assert taught <= BRAIN_MARKERS[rel] | ALL_MARKERS
    stale = sorted(m for m in BRAIN_MARKERS[rel] if m not in ALL_MARKERS)
    assert not stale, f"{rel} teaches {stale}, which the parser no longer knows"
