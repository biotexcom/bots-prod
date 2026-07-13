"""Drift-lock (ф2 §4.9): every module registering a WRITE tool references
signals.dialog_id — an event written during a captured dialog must carry the
two-way link. Read-only tool modules are exempt by the explicit list."""

from pathlib import Path

_WRITE_TOOL_MODULES = (
    Path("apps/potential/mcp_producer_tools.py"),
    Path("apps/lab/mcp_tools.py"),
)


def test_write_tool_modules_reference_dialog_id() -> None:
    for path in _WRITE_TOOL_MODULES:
        src = path.read_text(encoding="utf-8")
        assert "signals.dialog_id" in src, f"{path} misses the two-way link"
