"""The MCP foundation: a tiny registry of role-gated assistant tools.

Frozen after MCP1 (umbrella design): later phases ADD a tool file that calls
`register_tool` at import — zero edits here. This module imports ONLY aiogram,
dishka, and libs.models — NEVER a feature project (monorepo boundary; drift-locked
in tests/libs/mcp/test_no_project_import.py)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from aiogram import Bot
    from dishka import AsyncContainer

    from libs.models.enums import ManagerRole


@dataclass(frozen=True, slots=True)
class ToolContext:
    """Per-request identity handed to a tool at call time. Carries everything a
    tool needs without the tool importing aiogram/dishka itself."""

    telegram_id: int
    role: ManagerRole
    bot: Bot
    container: AsyncContainer


type ToolRun = Callable[[dict[str, Any], ToolContext], Awaitable[dict[str, Any]]]


@dataclass(frozen=True, slots=True)
class AssistantTool:
    """A thin tool wrapper (umbrella design): name + description + JSON input
    schema + the roles that may see/run it + the handler. `run` returns an MCP
    content dict (`{"content": [...], "is_error": bool}`)."""

    name: str
    description: str
    input_schema: dict[str, Any]
    roles: frozenset[ManagerRole]
    run: ToolRun


_REGISTRY: dict[str, AssistantTool] = {}


def register_tool(tool: AssistantTool) -> None:
    if tool.name in _REGISTRY:
        raise ValueError(f"tool {tool.name!r} already registered")
    _REGISTRY[tool.name] = tool


def all_tools() -> tuple[AssistantTool, ...]:
    """Immutable snapshot of registered tools (registration order)."""
    return tuple(_REGISTRY.values())


def clear_registry() -> None:
    """Test-only: reset the module-level registry between tests."""
    _REGISTRY.clear()
