from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.mcp.registry import ToolContext, clear_registry
from libs.models.enums import ManagerRole


def _ctx() -> ToolContext:
    return ToolContext(
        telegram_id=7, role=ManagerRole.OWNER, bot=MagicMock(), container=MagicMock()
    )


def test_build_options_without_context_has_no_mcp() -> None:
    clear_registry()
    pm = ClaudeProcessManager(cwd="/tmp", tools="Skill")
    opts = pm._build_options(None, remember=True, tool_context=None)
    assert not opts.mcp_servers
    # Empty list, NOT None: the SDK transport does list(allowed_tools), which
    # crashes on None (load-bearing — see _build_options).
    assert opts.allowed_tools == []


def test_build_options_with_context_wires_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_registry()
    fake_server = MagicMock()
    monkeypatch.setattr(
        "libs.llm.engine.claude_process_manager.build_assistant_server",
        lambda ctx: (fake_server, ["mcp__assistant__report_potential"]),
    )
    pm = ClaudeProcessManager(cwd="/tmp", tools="Skill")
    opts = pm._build_options(None, remember=True, tool_context=_ctx())
    assert opts.mcp_servers == {"assistant": fake_server}
    assert "mcp__assistant__report_potential" in (opts.allowed_tools or [])
