"""Assemble the in-process SDK MCP server for ONE requester. Role gate is
double-locked: a tool the role can't use is not added to the server (invisible
to Claude) AND the wrapped handler re-checks the role at call time."""

from __future__ import annotations

from typing import Any, cast

import structlog
from claude_agent_sdk import create_sdk_mcp_server, tool
from claude_agent_sdk.types import McpSdkServerConfig

from libs.llm.capture.model import TurnActor, TurnKind
from libs.llm.mcp.registry import AssistantTool, ToolContext, all_tools

logger = structlog.get_logger(__name__)

_SERVER_NAME = "assistant"

# ф2 §4.6 (D5): a tool result bigger than this is stored by reference (head +
# size flag) — the full text is re-derivable by re-running the read, so the
# turn row never carries a multi-KB blob (TOAST discipline, design §2).
_RESULT_INLINE_CAP = 8_000


def _result_payload(name: str, result: dict[str, Any]) -> dict[str, Any]:
    """The tool_result turn payload: joined text, error flag, size, and either
    the inline text or a 500-char head + by_reference flag when over the cap."""
    text = "".join(
        b.get("text", "")
        for b in result.get("content", [])
        if isinstance(b, dict) and b.get("type") == "text"
    )
    payload: dict[str, Any] = {
        "tool": name,
        "is_error": bool(result.get("is_error")),
        "size": len(text),
    }
    if len(text) <= _RESULT_INLINE_CAP:
        payload["text"] = text
    else:
        payload["text_head"] = text[:500]
        payload["by_reference"] = True
    return payload


def _tool_visible(tool: AssistantTool, ctx: ToolContext) -> bool:
    """Two-axis gate (design §5): a surface ctx checks the surface set; a
    role-only ctx (surface=None, the QA path) checks roles. A surface-gated tool
    (roles=∅) is therefore invisible to a role-only ctx, and a role-gated tool
    (surfaces=∅) is invisible under any foreign surface."""
    if ctx.surface is not None:
        return ctx.surface in tool.surfaces
    return ctx.role is not None and ctx.role in tool.roles


def build_assistant_server(
    ctx: ToolContext,
) -> tuple[McpSdkServerConfig | None, list[str]]:
    """Return (server config or None, allowed tool names) for `ctx`. None when
    no tool is visible — caller then passes no mcp_servers."""
    visible = [t for t in all_tools() if _tool_visible(t, ctx)]
    if not visible:
        return None, []

    sdk_tools = []
    for at in visible:

        @tool(at.name, at.description, at.input_schema)
        async def _handler(
            args: dict[str, Any],
            _at: AssistantTool = at,
            _ctx: ToolContext = ctx,
        ) -> dict[str, Any]:
            # _handler returns dict[str, Any] for the SDK's tool() contract; the
            # tool author's run() is precisely typed ToolResult — cast at this
            # one foreign boundary (a TypedDict is not a dict[str, Any] subtype).
            # Server-side double lock: defends a registry/filter bug.
            if not _tool_visible(_at, _ctx):
                logger.warning(
                    "mcp_tool_denied",
                    tool=_at.name,
                    role=_ctx.role.value if _ctx.role else None,
                    surface=_ctx.surface.value if _ctx.surface is not None else None,
                )
                # Denied: never ran → no tool_call/tool_result turn.
                return {
                    "content": [{"type": "text", "text": "forbidden"}],
                    "is_error": True,
                }
            # ф2 §4.6: record the invocation, then the outcome (success OR the
            # canned crash result). Enqueue-only — record_turn is sync and
            # exception-free, so capture can never break the tool path.
            cap = _ctx.signals.capture
            if cap is not None:
                cap.record_turn(
                    TurnActor.BRAIN,
                    TurnKind.TOOL_CALL,
                    {"tool": _at.name, "args": args},
                )
            try:
                result = cast("dict[str, Any]", await _at.run(args, _ctx))
            except Exception:
                # The SDK swallows a tool-handler exception into an isError
                # result that Claude consumes as a normal turn — it NEVER reaches
                # TelegramErrorHandler, so a bug here would be silent (no error
                # topic). This is the only choke point above every tool, so log
                # the crash ourselves before returning the error result
                # (error-handling.md §3 / logging.md §5: no silent bot failure).
                logger.exception(
                    "mcp_tool_crashed",
                    tool=_at.name,
                    role=_ctx.role.value if _ctx.role else None,
                )
                result = {
                    "content": [
                        {
                            "type": "text",
                            "text": "tool crashed — tell the user to try again later",
                        }
                    ],
                    "is_error": True,
                }
            if cap is not None:
                cap.record_turn(
                    TurnActor.CODE,
                    TurnKind.TOOL_RESULT,
                    _result_payload(_at.name, result),
                )
            return result

        sdk_tools.append(_handler)

    server = create_sdk_mcp_server(_SERVER_NAME, tools=sdk_tools)
    names = [f"mcp__{_SERVER_NAME}__{t.name}" for t in visible]
    return server, names
