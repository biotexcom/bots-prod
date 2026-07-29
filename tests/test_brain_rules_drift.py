"""fix-2 §4.7/§4.12 — grep-guards over `ai/**`.

Brain wording has no type checker: a rule can name a tool that no longer
exists, or teach a world the code retired, and nothing goes red. These greps
are that missing red.
"""

from __future__ import annotations

from tests.boundary_helpers import _REPO_ROOT, iter_repo_files

_ROOT = _REPO_ROOT
_AI = _ROOT / "ai"
_PRODUCER = _AI / "surfaces/potential-normalizer/.claude/rules/8-producer.md"


def _brain_texts() -> dict[str, str]:
    # iter_repo_files, never a raw walk: a raw one scans leftover worktree
    # copies and phantom-REDs (the repo's own tree-walk drift-lock).
    return {
        str(p.relative_to(_ROOT)): p.read_text(encoding="utf-8")
        for p in iter_repo_files(suffix=".md", under="ai")
    }


def test_producer_confirm_rule_names_the_three_facts() -> None:
    """Frame B (ledger 1): the confirm is ONE sentence carrying the program,
    the lab and the weekday date — and the machine-checked FACTS contract.
    A wording drift that drops the contract line silently breaks the code's
    cross-check, so the contract is pinned here."""
    src = _PRODUCER.read_text(encoding="utf-8")
    assert "## The confirm — one human sentence" in src
    assert '[[FACTS: {"appointment_date": "YYYY-MM-DD", "lab_id": N' in src
    for fact in ("the program", "the lab", "the date WITH its weekday"):
        assert fact in src, fact


def test_no_calibration_verbatims_in_the_brain() -> None:
    """The findings ledger's calibration examples are NEVER transferred into
    the brain in any form — not as a rule, not as an example (R1, and the
    ledger's own file rule). They are how the principles SOUND, not text to
    copy."""
    banned = ("Сартбаев", "SARTBAYEVA", "Ульжан", "ACC Lab DiaLab")
    for rel, text in _brain_texts().items():
        for phrase in banned:
            assert phrase not in text, f"{rel} carries the ledger verbatim {phrase!r}"
