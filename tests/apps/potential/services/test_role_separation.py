"""F2-68 case-3 (owner 2026-07-26, EXPLICIT): role separation is absolute.

A donor question NEVER reaches the surrogate doctor, nor vice versa — not even as
a yes/no gate. The ф6 donor-try node retires with the whole idea: the engine tool
`record_donor_answer`, the `EventDonorTrySink` adapter and its provider, and the
`donor_slice` filter that used to hand the second doctor only a SLICE of her
submissions. Forwards now carry ALL of the cycle's documents plus the prior
verdict verbatim.

The doctor-1 brain still NAMES the deleted tool until fix-6 — design §4.5b calls
that an accepted, dev-only window. This test guards the CODE half.
"""

from __future__ import annotations

import importlib

import pytest


@pytest.mark.parametrize(
    "dotted",
    [
        "apps.doctor.mcp_tools_donor",
        "apps.potential.adapters.donor_try_sink",
        "apps.potential.providers.donor_try_sink",
    ],
)
def test_donor_try_node_is_gone(dotted: str) -> None:
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(dotted)


def test_the_donor_answer_vocabulary_left_the_engine() -> None:
    """fix-6 T5b (owner 2026-07-28): the tool retired at fix-5, but the kind
    lingered in the engine vocabulary. The owner refuted the «persisted rows»
    argument — prod has ZERO conveyor tables (the F2-23 prod read) and the only
    `donor_answer` rows are disposable DEV data — so it is DEAD code, deleted
    end to end: «мы строим всё с самого начала и до конца»."""
    from apps.doctor.services.decision_rights import DecisionKind
    from libs.flows.observer_proposals import ObserverProposalKind

    assert "donor_answer" not in {m.value for m in ObserverProposalKind}
    assert "donor_answer" not in {m.value for m in DecisionKind}


def test_no_tool_named_record_donor_answer() -> None:
    # The registry is shared by every MCP surface (libs/llm/mcp/registry.py).
    from libs.llm.mcp.registry import all_tools

    assert not [
        t for t in all_tools() if getattr(t, "name", "") == "record_donor_answer"
    ]


def test_donor_slice_is_not_callable_anywhere() -> None:
    """The filter retires WITH the node: a transition forward must not be able
    to hand the next doctor a partial set.

    Checks CODE, not prose — the comments that explain the retirement naturally
    name it, and a bare word-grep would red on its own documentation (the
    `test_no_hardcoded_action_icons` trap)."""
    from tests.boundary_helpers import iter_repo_files

    offenders: list[str] = []
    for root in ("apps", "libs"):
        for path in iter_repo_files(suffix=".py", under=root):
            for lineno, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), 1
            ):
                code = line.split("#", 1)[0]
                if "donor_slice(" in code or "def donor_slice" in code:
                    offenders.append(f"{path}:{lineno}")
    assert not offenders, f"donor_slice is still reachable: {offenders}"


def test_the_doctor_brain_cannot_dispatch_a_card_itself() -> None:
    """F2-67 residue, VERIFIED rather than assumed (plan T14 step 7).

    The design asserts «the brain never switches programs or dispatches cards
    itself — enforced by tool gating, proposals only». The evidence:

    * the doctor-operator surface exposes exactly four tools — `propose_relay`,
      `read_case_file`, `record_decision`, `record_response` (the `name=` set in
      `apps/doctor/mcp_tools*.py`). None of them dispatches: dispatching is
      `DoctorDispatchService`, fired by CODE from the collected-set sink and the
      sweep, with no MCP surface at all.
    * `record_decision` — the only tool that can move a program — is
      surface-gated to `DOCTOR_OPERATOR` and, before it commits, resolves a
      CITED rights holder (`_cited_actor`, mcp_tools_decision.py). The brain
      cannot invent an author, so «proposals only» is enforced by code, not by
      prompt wording.

    This test is the drift-lock: a new dispatch-capable tool on the doctor
    surface reds it.
    """
    import importlib

    from libs.llm.mcp.registry import all_tools, clear_registry
    from libs.models.enums import Surface

    # The registry is a module-level GLOBAL populated by import side effects,
    # and other suites clear it between their own tests (`clear_registry()` in
    # the producer-tool fixtures). A plain `import_module` is a no-op once the
    # module is in sys.modules, so after someone else's clear this test would
    # read an EMPTY doctor set and fail on ordering alone. Establish the state
    # this test asserts on — clear, then RELOAD so each module re-registers.
    clear_registry()
    for module in (
        "apps.doctor.mcp_tools",
        "apps.doctor.mcp_tools_decision",
        "apps.doctor.mcp_tools_observer",
    ):
        importlib.reload(importlib.import_module(module))

    doctor_tools = {
        t.name
        for t in all_tools()
        if Surface.DOCTOR_OPERATOR in getattr(t, "surfaces", frozenset())
    }
    assert doctor_tools == {
        "propose_relay",
        "read_case_file",
        "record_decision",
        "record_response",
    }, doctor_tools
