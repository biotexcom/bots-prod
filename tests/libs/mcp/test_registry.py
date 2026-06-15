from __future__ import annotations

import pytest

from libs.mcp.registry import AssistantTool, all_tools, clear_registry, register_tool
from libs.models.enums import ManagerRole


@pytest.fixture(autouse=True)
def _clean():
    clear_registry()
    yield
    clear_registry()


async def _run(args, ctx):  # noqa: ANN001
    return {"ok": True}


def _tool(name: str, roles: frozenset[ManagerRole]) -> AssistantTool:
    return AssistantTool(
        name=name,
        description="d",
        input_schema={"type": "object", "properties": {}},
        roles=roles,
        run=_run,
    )


def test_register_and_list():
    t = _tool("report_potential", frozenset(ManagerRole))
    register_tool(t)
    assert all_tools() == (t,)


def test_duplicate_name_rejected():
    register_tool(_tool("x", frozenset({ManagerRole.OWNER})))
    with pytest.raises(ValueError, match="already registered"):
        register_tool(_tool("x", frozenset({ManagerRole.OWNER})))


def test_all_tools_is_immutable_snapshot():
    register_tool(_tool("a", frozenset({ManagerRole.OWNER})))
    snap = all_tools()
    register_tool(_tool("b", frozenset({ManagerRole.OWNER})))
    assert len(snap) == 1  # snapshot, not a live view
