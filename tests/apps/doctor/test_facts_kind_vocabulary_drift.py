"""f9 §4.5 drift-lock: every FACTS decision kind the doctor brain names must be
an ObserverProposalKind member. F2-06: an unknown kind now files CLARIFY/unsure
(never a confident VERDICT) — this lock keeps every DOCUMENTED kind a member so a
documented decision never degrades to a clarify (grill §5.1)."""

from __future__ import annotations

import re

from libs.flows.observer_proposals import ObserverProposalKind
from tests.boundary_helpers import iter_repo_files

_BUNDLE = "ai/surfaces/doctor-operator"


def test_every_brain_facts_kind_is_an_enum_member() -> None:
    text = "\n".join(
        p.read_text(encoding="utf-8")
        for p in iter_repo_files(suffix=".md", under=_BUNDLE)
    )
    kinds = set(re.findall(r'"kind":\s*"([a-z_]+)"', text))
    assert kinds, "the brain names no FACTS kinds — the grep went stale"
    members = {m.value for m in ObserverProposalKind}
    assert kinds <= members, f"brain names unknown kinds: {kinds - members}"


def test_pre_entry_is_a_decision_hook_kind() -> None:
    from libs.flows.observer_proposals import _DECISION_HOOK_KINDS

    assert ObserverProposalKind.PRE_ENTRY in _DECISION_HOOK_KINDS


# fix-6 T5b (owner 2026-07-28): `test_donor_answer_is_a_decision_hook_kind`
# is DELETED with the kind itself — the after-a-reject donor question retired
# at fix-5 and its vocabulary left the engine here. The surviving guard lives
# in tests/apps/potential/services/test_role_separation.py.
