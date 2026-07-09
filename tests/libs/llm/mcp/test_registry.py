from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest

from libs.llm.mcp.registry import (
    AssistantTool,
    ToolContext,
    ToolResult,
    all_tools,
    clear_registry,
    register_tool,
)
from libs.models.enums import ManagerRole


@pytest.fixture(autouse=True)
def _clean() -> Iterator[None]:
    clear_registry()
    yield
    clear_registry()


async def _run(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    return {"content": []}


def test_tool_signals_fresh_per_context_and_deliver_flag_defaults_false() -> None:
    # fix-4 §4.1 grill §5.8: a reused ToolContext would leak a stale
    # deliver_committed into a later confirm — signals are per-confirm.
    from unittest.mock import MagicMock

    a = ToolContext(telegram_id=1, bot=MagicMock(), container=MagicMock())
    b = ToolContext(telegram_id=1, bot=MagicMock(), container=MagicMock())
    assert a.signals is not b.signals
    assert a.signals.deliver_committed is False


def _tool(name: str, roles: frozenset[ManagerRole]) -> AssistantTool:
    return AssistantTool(
        name=name,
        description="d",
        input_schema={"type": "object", "properties": {}},
        roles=roles,
        run=_run,
    )


def test_register_and_list() -> None:
    t = _tool("report_potential", frozenset(ManagerRole))
    register_tool(t)
    assert all_tools() == (t,)


def test_duplicate_name_rejected() -> None:
    register_tool(_tool("x", frozenset({ManagerRole.OWNER})))
    with pytest.raises(ValueError, match="already registered"):
        register_tool(_tool("x", frozenset({ManagerRole.OWNER})))


def test_dead_tool_gated_to_nobody_rejected() -> None:
    # roles=∅ AND surfaces=∅ → invisible to every context (a dead registration);
    # the two-axis gate checks one set or the other, so neither ever matches.
    with pytest.raises(ValueError, match="gated to nobody"):
        register_tool(_tool("ghost", frozenset()))


def test_all_tools_is_immutable_snapshot() -> None:
    register_tool(_tool("a", frozenset({ManagerRole.OWNER})))
    snap = all_tools()
    register_tool(_tool("b", frozenset({ManagerRole.OWNER})))
    assert len(snap) == 1  # snapshot, not a live view


# ---- MED0 D4: surface axis fields ----------------------------------------------


def test_assistant_tool_defaults_surfaces_empty() -> None:
    tool = AssistantTool(
        name="t", description="d", input_schema={}, roles=frozenset(), run=_run
    )
    assert tool.surfaces == frozenset()


def test_tool_context_defaults_surface_none(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    ctx = make_tool_context()
    assert ctx.surface is None


def test_tool_context_file_kind_defaults_none_and_is_settable(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    from unittest.mock import MagicMock

    from libs.models.enums import Surface

    assert make_tool_context().file_kind is None
    ctx = ToolContext(
        telegram_id=1,
        role=None,
        bot=MagicMock(),
        container=MagicMock(),
        surface=Surface.LAB_OPERATOR,
        file_kind="video",
    )
    assert ctx.file_kind == "video"
