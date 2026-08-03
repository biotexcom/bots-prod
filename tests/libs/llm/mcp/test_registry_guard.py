"""Drift-lock: clearing the tool registry must not poison later tests.

`_REGISTRY` is process-global and every tool lands in it through an IMPORT
side-effect (a `register()` call at the module bottom — or, for `read_file`, a
bare module-level `register_tool()`). An import never re-runs, so a test calling
`clear_registry()` used to leave every later test in the same xdist worker with
a registry missing those tools — `all_tools()` then silently lost `send_to_lab`
/ `deliver_to_topic`, and the producer E2E failed at random depending on which
tests worksteal happened to co-locate.

`rebuild_tool_registry()` (root conftest, run by the autouse `_tool_registry_guard`
whenever a test changed the registry) restores the invariant: the registry holds
the tools of every tool module imported in this process.
"""

from __future__ import annotations

from pathlib import Path

import pytest

# Module-level (not in-test) so ANY worker that collects this file has the tool
# modules imported — that is the precondition the guard is expected to restore.
import apps.potential.mcp_producer_tools  # noqa: F401
from libs.llm.mcp.registry import all_tools, clear_registry
from tests.conftest import _TOOL_MODULES, _registry_guard, rebuild_tool_registry

# lab-one §4.13 dropped `record_analysis` with the lab intake operator —
# the lab surface has no model-facing write tool any more.
_EXPECTED = frozenset({"send_to_lab", "deliver_to_topic"})
_REPO_ROOT = Path(__file__).parents[4]


def test_rebuild_restores_tools_wiped_by_clear_registry() -> None:
    clear_registry()
    assert all_tools() == ()

    rebuild_tool_registry()

    assert {tool.name for tool in all_tools()} >= _EXPECTED


def test_guard_body_repairs_a_cleared_registry() -> None:
    # Drives the guard generator directly (setup → offence → teardown) — the
    # deterministic body-lock: if the teardown stops repairing, this test is the
    # one that goes red, not a random later E2E.
    guard = _registry_guard()
    next(guard)
    clear_registry()
    with pytest.raises(StopIteration):
        next(guard)
    assert {tool.name for tool in all_tools()} >= _EXPECTED


def test_tool_modules_lists_every_registering_module() -> None:
    # Source-grep (testing.md §27): `_TOOL_MODULES` is hand-written, so a NEW tool
    # module would silently fall out of the repair and bring the flake back for its
    # tools. Registration lives in exactly the modules that call `register_tool(`.
    registering = {
        ".".join(path.relative_to(_REPO_ROOT).with_suffix("").parts)
        for root in ("apps", "libs")
        for path in (_REPO_ROOT / root).rglob("*.py")
        if "register_tool(" in path.read_text(encoding="utf-8")
    } - {"libs.llm.mcp.registry"}  # the module that DEFINES register_tool

    assert registering == set(_TOOL_MODULES)


def test_registry_guard_runs_for_every_test(request: pytest.FixtureRequest) -> None:
    # The repair only reaches the suite through the autouse fixture; without this
    # lock, dropping `autouse=True` would silently bring the flake back (every
    # other test still passes — that is exactly how it hid).
    assert "_tool_registry_guard" in request.fixturenames
