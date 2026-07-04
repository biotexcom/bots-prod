from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.llm.mcp.registry import (
    AssistantTool,
    ToolContext,
    ToolResult,
    clear_registry,
    register_tool,
)
from libs.llm.mcp.server import build_assistant_server
from libs.models.enums import ManagerRole


@pytest.fixture(autouse=True)
def _clean() -> Iterator[None]:
    clear_registry()
    yield
    clear_registry()


def _ctx(role: ManagerRole) -> ToolContext:
    return ToolContext(telegram_id=1, role=role, bot=MagicMock(), container=MagicMock())


def _tool(name: str, roles: frozenset[ManagerRole], run: Any) -> None:
    register_tool(
        AssistantTool(
            name=name,
            description="d",
            input_schema={"type": "object", "properties": {}},
            roles=roles,
            run=run,
        )
    )


def test_visible_tool_yields_server_and_name() -> None:
    _tool("report_potential", frozenset(ManagerRole), AsyncMock(return_value={}))
    server, names = build_assistant_server(_ctx(ManagerRole.OWNER))
    assert server is not None
    assert names == ["mcp__assistant__report_potential"]


def test_role_excluded_tool_is_invisible() -> None:
    _tool("owner_only", frozenset({ManagerRole.OWNER}), AsyncMock())
    server, names = build_assistant_server(_ctx(ManagerRole.TRAINEE))
    assert server is None
    assert names == []


def test_role_gated_tool_invisible_to_none_role_ctx() -> None:
    # 1c §4.9 (plan C3): role=None = surface-authenticated caller (whitelisted
    # lab operator, no managers row) — a role-gated QA tool must stay invisible.
    _tool("owner_only", frozenset({ManagerRole.OWNER}), AsyncMock())
    ctx = ToolContext(
        telegram_id=1, role=None, bot=MagicMock(), container=MagicMock()
    )
    server, names = build_assistant_server(ctx)
    assert server is None
    assert names == []


@pytest.mark.asyncio
async def test_server_side_role_recheck_blocks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = AsyncMock(return_value={"content": [{"type": "text", "text": "ok"}]})
    _tool("report_potential", frozenset({ManagerRole.OWNER}), run)
    # Build for OWNER (tool visible), then invoke its handler with the OWNER ctx
    # to prove the in-handler re-check (double lock) allows the legitimate role.
    from libs.llm.mcp import server as srv

    captured: dict[str, Any] = {}
    monkeypatch.setattr(
        srv,
        "create_sdk_mcp_server",
        lambda name, tools: captured.setdefault("tools", tools) or MagicMock(),
    )
    build_assistant_server(_ctx(ManagerRole.OWNER))
    handler = captured["tools"][0].handler
    out = await handler({"window": "today"})  # ctx role was OWNER → allowed
    assert run.await_count == 1
    assert out["content"][0]["text"] == "ok"


@pytest.mark.asyncio
async def test_server_side_role_recheck_denies(monkeypatch: pytest.MonkeyPatch) -> None:
    # The SECOND lock: even if a registry/filter bug let a wrong-role ctx reach
    # the handler, the in-handler re-check refuses and never calls run().
    run = AsyncMock(return_value={"content": [{"type": "text", "text": "ok"}]})
    _tool("owner_only", frozenset({ManagerRole.OWNER}), run)
    from libs.llm.mcp import server as srv

    captured: dict[str, Any] = {}
    monkeypatch.setattr(
        srv,
        "create_sdk_mcp_server",
        lambda name, tools: captured.setdefault("tools", tools) or MagicMock(),
    )
    build_assistant_server(_ctx(ManagerRole.OWNER))
    handler = captured["tools"][0].handler
    # Invoke the captured handler with a downgraded ctx (simulates the bug).
    out = await handler({}, _ctx=_ctx(ManagerRole.TRAINEE))
    assert run.await_count == 0
    assert out["is_error"] is True
    assert out["content"][0]["text"] == "forbidden"


@pytest.mark.asyncio
async def test_tool_crash_is_logged_and_returns_is_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A bug-class exception inside a tool's run() is swallowed by the SDK into a
    # tool-error that Claude consumes as a NORMAL turn — so it would NEVER reach
    # the error topic. This choke point must log it (→ TelegramErrorHandler) AND
    # return is_error, else the bot fails silently (error-handling.md §3).
    run = AsyncMock(side_effect=KeyError("boom"))
    _tool("report_potential", frozenset(ManagerRole), run)
    from libs.llm.mcp import server as srv

    captured: dict[str, Any] = {}
    monkeypatch.setattr(
        srv,
        "create_sdk_mcp_server",
        lambda name, tools: captured.setdefault("tools", tools) or MagicMock(),
    )
    log = MagicMock()
    monkeypatch.setattr(srv, "logger", log)
    build_assistant_server(_ctx(ManagerRole.OWNER))
    handler = captured["tools"][0].handler
    out = await handler({})
    assert run.await_count == 1
    assert out["is_error"] is True
    assert "crashed" in out["content"][0]["text"]
    log.exception.assert_called_once()


# ---- MED0 D4: two-axis (role + surface) visibility -----------------------------

from libs.llm.mcp.server import _tool_visible  # noqa: E402
from libs.models.enums import Surface  # noqa: E402


async def _ok_run(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    return {"content": [{"type": "text", "text": "ok"}]}


def _surface_tool() -> AssistantTool:
    return AssistantTool(
        name="read_file_x",
        description="d",
        input_schema={},
        roles=frozenset(),
        run=_ok_run,
        surfaces=frozenset({Surface.DOCUMENT_READER}),
    )


def _role_tool() -> AssistantTool:
    return AssistantTool(
        name="report_x",
        description="d",
        input_schema={},
        roles=frozenset({ManagerRole.OWNER}),
        run=_ok_run,
    )


def test_surface_tool_visible_only_under_its_surface(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    tool = _surface_tool()
    in_surface = make_tool_context(
        role=None, surface=Surface.DOCUMENT_READER
    )
    foreign = make_tool_context(role=None, surface=Surface.QA)
    role_only = make_tool_context(role=ManagerRole.OWNER, surface=None)
    assert _tool_visible(tool, in_surface) is True
    assert _tool_visible(tool, foreign) is False
    assert _tool_visible(tool, role_only) is False


def test_role_tool_unchanged_under_surface_none(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    tool = _role_tool()
    owner = make_tool_context(role=ManagerRole.OWNER, surface=None)
    other = make_tool_context(role=ManagerRole.MANAGER, surface=None)
    under_surface = make_tool_context(
        role=ManagerRole.OWNER, surface=Surface.DOCUMENT_READER
    )
    assert _tool_visible(tool, owner) is True
    assert _tool_visible(tool, other) is False
    assert _tool_visible(tool, under_surface) is False  # surface set → role axis off


def test_build_server_filters_by_surface(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    clear_registry()
    register_tool(_surface_tool())
    _server, names = build_assistant_server(
        make_tool_context(role=None, surface=Surface.DOCUMENT_READER)
    )
    assert names == ["mcp__assistant__read_file_x"]
    server2, names2 = build_assistant_server(
        make_tool_context(role=None, surface=Surface.QA)
    )
    assert server2 is None and names2 == []
    clear_registry()
