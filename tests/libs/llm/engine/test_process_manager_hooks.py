"""`ClaudeProcessManager(hooks=...)` passthrough — the claim-guard seatbelt
(and any future SDK hook set) must reach `ClaudeAgentOptions.hooks` in BOTH
option branches: brain-injection mode and legacy mode."""

from __future__ import annotations

from pathlib import Path

from claude_agent_sdk import HookMatcher

from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.mcp.registry import clear_registry


def _hooks() -> dict[str, list[HookMatcher]]:
    async def _cb(input_data: object, tool_use_id: object, context: object) -> dict:
        return {}

    return {"Stop": [HookMatcher(hooks=[_cb])]}


def test_default_manager_has_no_hooks() -> None:
    clear_registry()
    pm = ClaudeProcessManager(cwd="/tmp")
    opts = pm._build_options(None, remember=True, tool_context=None)
    assert opts.hooks is None


def test_hooks_reach_options_legacy_mode() -> None:
    clear_registry()
    hooks = _hooks()
    pm = ClaudeProcessManager(cwd="/tmp", hooks=hooks)
    opts = pm._build_options(None, remember=True, tool_context=None)
    assert opts.hooks is hooks


def test_hooks_reach_options_brain_mode(tmp_path: Path) -> None:
    clear_registry()
    (tmp_path / "CLAUDE.md").write_text("brain", encoding="utf-8")
    hooks = _hooks()
    pm = ClaudeProcessManager(cwd=str(tmp_path), brain_dir=str(tmp_path), hooks=hooks)
    opts = pm._build_options(None, remember=True, tool_context=None)
    assert opts.hooks is hooks
