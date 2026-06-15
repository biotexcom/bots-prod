from __future__ import annotations

import importlib

from libs.mcp.registry import all_tools, clear_registry
from libs.models.enums import ManagerRole


def test_report_tool_registered_for_all_roles() -> None:
    clear_registry()
    import potential.mcp_tools

    importlib.reload(potential.mcp_tools)  # re-run register_tool
    names = {t.name for t in all_tools()}
    assert "report_potential" in names
    tool = next(t for t in all_tools() if t.name == "report_potential")
    assert ManagerRole.OWNER in tool.roles
    assert ManagerRole.TRAINEE in tool.roles  # report identical for all roles
    assert ManagerRole.MANAGER in tool.roles
