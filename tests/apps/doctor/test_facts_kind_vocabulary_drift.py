"""The FACTS grammar is RETIRED (the no-button rework): the brain records
decisions through its tools directly and never raises a confirm screen, so no
`"kind": "…"` FACTS token may survive anywhere in the doctor bundle — a
leftover would teach the brain a marker no code parses anymore. The decision
hook wiring below stays: the shared proposals infra still serves other
surfaces, and pre_entry must stay a decision-hook kind there."""

from __future__ import annotations

import re

from libs.flows.observer_proposals import ObserverProposalKind
from tests.boundary_helpers import iter_repo_files

_BUNDLE = "ai/surfaces/doctor-operator"


def test_the_brain_names_no_facts_kinds() -> None:
    text = "\n".join(
        p.read_text(encoding="utf-8")
        for p in iter_repo_files(suffix=".md", under=_BUNDLE)
    )
    kinds = set(re.findall(r'"kind":\s*"([a-z_]+)"', text))
    assert not kinds, f"confirm-era FACTS kinds survive the brain: {kinds}"


def test_pre_entry_is_a_decision_hook_kind() -> None:
    from libs.flows.observer_proposals import _DECISION_HOOK_KINDS

    assert ObserverProposalKind.PRE_ENTRY in _DECISION_HOOK_KINDS
