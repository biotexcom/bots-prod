# MCP two-axis gate — role + surface (MED0 D4)

System reference for the second visibility axis added to the assistant MCP
registry so conduit tools are gated by the running BRAIN, not the human's role.

## Files
- `libs/mcp/registry.py` — `AssistantTool.surfaces`, `ToolContext.surface`.
- `libs/mcp/server.py` — `_tool_visible` predicate; filter + double-lock.

## The fields
- `ToolContext.surface: Surface | None = None` — which brain is running. `None` =
  the QA path (role-gated). A conduit surface sets it.
- `AssistantTool.surfaces: frozenset[Surface] = frozenset()` — empty = NOT
  surface-gated (role-gated QA tools). A conduit tool lists the CALLER surfaces
  that may see it.

## The predicate
```
_tool_visible(tool, ctx) =
    (ctx.surface in tool.surfaces)      if ctx.surface is not None
    (ctx.role in tool.roles)            if ctx.surface is None
```
Consequences: a surface-gated tool (`roles=∅`) is invisible to a role-only ctx; a
role-gated tool (`surfaces=∅`) is invisible under any foreign surface. When a
surface is set the role axis is ignored entirely.

## Role path unchanged
With `ctx.surface is None` the predicate is exactly the old `ctx.role in
tool.roles`, so every existing QA tool behaves identically. The change is purely
additive (both new fields default to the empty / None case).

## Double lock
`build_assistant_server` filters the registry with `_tool_visible` (a tool the ctx
can't use is not added to the server, invisible to Claude) AND the wrapped handler
re-checks `_tool_visible` at call time, returning `{is_error: True,
content:[forbidden]}` and logging `mcp_tool_denied` (with role + surface) if a
forged/buggy ctx reaches it. (This replaces the former `mcp_tool_role_denied`.)

## Boundary discipline
`Surface` lives in `libs/models/enums.py`, not `libs/llm/engine`, so `libs/mcp`
imports it without crossing the aiogram/dishka/libs.models boundary (drift-locked
in `tests/libs/mcp/test_no_project_import.py`).

## Tests
`tests/libs/mcp/test_server.py` — surface-tool visible only under its surface,
role-tool unchanged under `surface=None`, build-server filters by surface, plus
the existing double-lock allow/deny tests (still green).
