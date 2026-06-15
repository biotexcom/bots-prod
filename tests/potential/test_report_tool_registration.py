from __future__ import annotations

import importlib
from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.mcp.registry import ToolContext, all_tools, clear_registry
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


@pytest.mark.asyncio
async def test_tool_run_surfaces_build_failure_as_is_error() -> None:
    # A build failure inside the tool must NOT vanish into the MCP layer: _run
    # returns is_error so Claude apologizes instead of hallucinating a result.
    from potential.errors import ReportBuildError
    from potential.mcp_tools import _run

    svc = AsyncMock()
    svc.build_file.side_effect = ReportBuildError("boom")
    container = MagicMock()
    container.get = AsyncMock(return_value=svc)
    ctx = ToolContext(
        telegram_id=7, role=ManagerRole.OWNER, bot=AsyncMock(), container=container
    )
    out = await _run({"start": "2026-06-01", "end": "2026-06-15", "mode": "file"}, ctx)
    assert out["is_error"] is True
